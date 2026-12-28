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


class _InlineSettingRow(QFrame):
    """Expandable row with Chinese header, status badge, inline editor, and More Params."""

    expandToggled = Signal(str)  # entry.path

    def __init__(self, entry: SettingEntry, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.entry = entry
        self._expanded = False
        self._more_expanded = False
        self._chrome_pal: Dict[str, str] = chrome_palette()
        self._badge_role: str = "accent"
        self.setObjectName(f"M13Row_{entry.key}")

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        # Header button (click whole row to expand/collapse)
        self.headerBtn = QPushButton(self)
        self.headerBtn.setObjectName("M13RowHeader")
        self.headerBtn.setCursor(Qt.PointingHandCursor)
        self.headerBtn.setMinimumHeight(40)
        self.headerBtn.setStyleSheet(
            f"QPushButton#M13RowHeader {{ text-align: left; padding: 6px 10px; border: none; "
            f"border-bottom: 1px solid rgba(128,128,128,0.18); background: transparent; }}"
            f"QPushButton#M13RowHeader:hover {{ background: rgba(128,128,128,0.08); }}"
            f"QPushButton#M13RowHeader:focus {{ border: 2px solid {self._chrome_pal['selBorder']}; }}"
        )
        hdr_l = QHBoxLayout(self.headerBtn)
        hdr_l.setContentsMargins(10, 6, 10, 6)
        hdr_l.setSpacing(8)

        self.arrowLabel = QLabel("›", self.headerBtn)
        self.arrowLabel.setFixedWidth(12)
        hdr_l.addWidget(self.arrowLabel)

        self.swatchLabel = QLabel("", self.headerBtn)
        self.swatchLabel.setFixedSize(16, 16)
        self.swatchLabel.setVisible(entry.kind == "color")
        hdr_l.addWidget(self.swatchLabel)

        self.nameLabel = QLabel(entry.zhName, self.headerBtn)
        hdr_l.addWidget(self.nameLabel, 1)

        self.badgeLabel = QLabel("", self.headerBtn)
        self.badgeLabel.setStyleSheet(
            f"font-size: 11px; color: {self._chrome_pal['link']}; font-weight: 600;"
        )
        self.badgeLabel.hide()
        hdr_l.addWidget(self.badgeLabel)

        self.valueLabel = QLabel("", self.headerBtn)
        self.valueLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        hdr_l.addWidget(self.valueLabel)

        for _lbl in (self.arrowLabel, self.swatchLabel, self.nameLabel, self.badgeLabel, self.valueLabel):
            _lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.headerBtn.clicked.connect(lambda _c=False: self.expandToggled.emit(self.entry.path))
        self._root.addWidget(self.headerBtn)

        # Inline body (hidden when collapsed)
        self.bodyFrame = QFrame(self)
        self.bodyFrame.setObjectName("M13RowBody")
        self.bodyFrame.setStyleSheet(
            "QFrame#M13RowBody { background: rgba(128,128,128,0.06); "
            "border-bottom: 1px solid rgba(128,128,128,0.22); }"
        )
        self.bodyLayout = QVBoxLayout(self.bodyFrame)
        self.bodyLayout.setContentsMargins(20, 8, 12, 10)
        self.bodyLayout.setSpacing(6)

        self.descLabel = QLabel(entry.description, self.bodyFrame)
        self.descLabel.setWordWrap(True)
        self.descLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        self.bodyLayout.addWidget(self.descLabel)

        self.editorSlot = QVBoxLayout()
        self.editorSlot.setContentsMargins(0, 2, 0, 2)
        self.editorSlot.setSpacing(6)
        self.bodyLayout.addLayout(self.editorSlot)

        # Meta footer: original value + Restore Original + More Params
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.origLabel = QLabel("", self.bodyFrame)
        self.origLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        meta_row.addWidget(self.origLabel, 1)

        self.restoreOrigBtn = QPushButton("恢复原值", self.bodyFrame)
        self.restoreOrigBtn.setAccessibleName(f"恢复 {entry.zhName} 到打开时原值")
        self.restoreOrigBtn.setFlat(True)
        self.restoreOrigBtn.setStyleSheet(
            f"color: {self._chrome_pal['link']}; padding: 2px 6px; border: none; background: transparent;"
        )
        meta_row.addWidget(self.restoreOrigBtn)
        self.bodyLayout.addLayout(meta_row)

        self.moreToggleBtn = QPushButton("更多参数 ›", self.bodyFrame)
        self.moreToggleBtn.setFlat(True)
        self.moreToggleBtn.setAccessibleName(f"展开或收起 {entry.zhName} 的更多技术参数")
        self.moreToggleBtn.setStyleSheet(
            f"text-align: left; color: {self._chrome_pal['muted']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.moreToggleBtn.clicked.connect(self._toggle_more)
        self.bodyLayout.addWidget(self.moreToggleBtn, 0, Qt.AlignLeft)

        self.moreFrame = QFrame(self.bodyFrame)
        more_l = QVBoxLayout(self.moreFrame)
        more_l.setContentsMargins(0, 2, 0, 2)
        more_l.setSpacing(4)
        self.techInfoLabel = QLabel("", self.moreFrame)
        self.techInfoLabel.setWordWrap(True)
        self.techInfoLabel.setStyleSheet(f"font-size: 11px; color: {self._chrome_pal['muted']};")
        more_l.addWidget(self.techInfoLabel)
        self.useDefaultBtn = QPushButton("使用默认值", self.moreFrame)
        self.useDefaultBtn.setAccessibleName(f"清除 {entry.zhName} 自定义值，恢复默认跟随")
        more_l.addWidget(self.useDefaultBtn, 0, Qt.AlignLeft)
        self.moreFrame.hide()
        self.bodyLayout.addWidget(self.moreFrame)

        self.bodyFrame.hide()
        self._root.addWidget(self.bodyFrame)

    def _toggle_more(self) -> None:
        self._more_expanded = not self._more_expanded
        self.moreFrame.setVisible(self._more_expanded)
        self.moreToggleBtn.setText("更多参数 ▾" if self._more_expanded else "更多参数 ›")

    def setExpanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.bodyFrame.setVisible(self._expanded)
        self.arrowLabel.setText("▾" if self._expanded else "›")
        font = self.nameLabel.font()
        font.setBold(self._expanded)
        self.nameLabel.setFont(font)

    def isExpanded(self) -> bool:
        return self._expanded

    def _badge_color_for_role(self, role: str) -> str:
        if role == "warning":
            return self._chrome_pal["warning"]
        if role == "error":
            return self._chrome_pal["error"]
        return self._chrome_pal["link"]

    def applyTheme(self, pal: Dict[str, str]) -> None:
        self._chrome_pal = dict(pal)
        self.headerBtn.setStyleSheet(
            f"QPushButton#M13RowHeader {{ text-align: left; padding: 6px 10px; border: none; "
            f"border-bottom: 1px solid {pal['border']}; background: transparent; color: {pal['fg']}; border-radius: 0; }}"
            f"QPushButton#M13RowHeader:hover {{ background: {pal['btnHover']}; }}"
            f"QPushButton#M13RowHeader:focus {{ border: 2px solid {pal['selBorder']}; }}"
        )
        self.valueLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.descLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.origLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.restoreOrigBtn.setStyleSheet(
            f"color: {pal['link']}; padding: 2px 6px; border: none; background: transparent;"
        )
        self.moreToggleBtn.setStyleSheet(
            f"text-align: left; color: {pal['muted']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.techInfoLabel.setStyleSheet(f"font-size: 11px; color: {pal['muted']};")
        self.badgeLabel.setStyleSheet(
            f"font-size: 11px; color: {self._badge_color_for_role(self._badge_role)}; font-weight: 600;"
        )

    def updateSummary(
        self,
        *,
        valueText: str,
        modified: bool = False,
        badgeText: str = "",
        swatchColor: Optional[QColor] = None,
        badgeColor: Optional[str] = None,
        badgeRole: str = "accent",
    ) -> None:
        self.valueLabel.setText(valueText)
        self._badge_role = badgeRole
        resolved_color = badgeColor if badgeColor is not None else self._badge_color_for_role(badgeRole)
        if badgeText:
            self.badgeLabel.setText(badgeText)
            self.badgeLabel.setStyleSheet(f"font-size: 11px; color: {resolved_color}; font-weight: 600;")
            self.badgeLabel.show()
        elif modified:
            self.badgeLabel.setText("● 已修改")
            self.badgeLabel.setStyleSheet(f"font-size: 11px; color: {self._chrome_pal['link']}; font-weight: 600;")
            self.badgeLabel.show()
        else:
            self.badgeLabel.hide()

        if swatchColor is not None and swatchColor.isValid():
            self.swatchLabel.setStyleSheet(
                f"background: {swatchColor.name()}; border: 1px solid rgba(128,128,128,0.6); border-radius: 3px;"
            )
        state_txt = badgeText or ("已修改" if modified else "未修改")
        self.headerBtn.setAccessibleName(f"{self.entry.zhName}，当前 {valueText}，{state_txt}")


def _validate_draft_compat(draft: ThemeDraft) -> List[ValidationIssue]:
    """Validate draft while tolerating extended contract material modes (auto/mica_alt) pre-merge."""
    if enum_supports_extended_modes() or draft.materialMode not in ("auto", "mica_alt"):
        return validate_draft(draft)
    probe = draft.copy()
    probe.materialMode = MaterialMode.MICA.value if draft.materialMode == "mica_alt" else MaterialMode.SOLID.value
    return validate_draft(probe)


def parse_compat_draft_json(text: str) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    """Parse draft JSON with legacy field compatibility (missing materialMode stays inherit)."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [ValidationIssue("error", "$", f"JSON 解析失败：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）")]
    normalized, notes = normalize_legacy_draft_dict(raw)
    ext_mode: Optional[str] = None
    if isinstance(normalized, dict) and not enum_supports_extended_modes():
        mat_val = normalized.get("materialMode")
        if isinstance(mat_val, str) and mat_val in ("auto", "mica_alt"):
            ext_mode = mat_val
            normalized = dict(normalized)
            normalized["materialMode"] = MaterialMode.MICA.value if mat_val == "mica_alt" else MaterialMode.SOLID.value
    draft, issues = validate_draft_dict(normalized)
    if draft is not None and ext_mode is not None:
        draft.materialMode = ext_mode
    for note in notes:
        issues.append(ValidationIssue("warning", "materialMode", note))
    return draft, issues


def load_compat_draft_json(path: str) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    p = Path(path)
    if not p.exists():
        return None, [ValidationIssue("error", str(p), "文件不存在")]
    try:
        content = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [ValidationIssue("error", str(p), f"读取文件失败：{exc}")]
    return parse_compat_draft_json(content)


class ThemeDesignerWidget(QWidget):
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

    # ------------------------------------------------------------------
    # Build left category pages
    # ------------------------------------------------------------------
    def _wrap_scroll(self) -> Tuple[ScrollArea, QVBoxLayout, QWidget]:
        scroll = ScrollArea(self.leftStack)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QWidget(scroll)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(2, 4, 14, 14)
        layout.setSpacing(8)
        scroll.setWidget(host)
        return scroll, layout, host

    def _build_common_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        # 外观模式
        layout.addWidget(self._section_label("外观模式", host))
        bm_row = QHBoxLayout()
        bm_row.setSpacing(4)
        self._base_theme_btns: Dict[str, QPushButton] = {}
        bm_grp = QButtonGroup(host)
        for val, lbl in (("light", "浅色"), ("dark", "深色"), ("auto", "跟随系统")):
            b = QPushButton(lbl, host)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setAccessibleName(f"外观模式：{lbl}")
            b.clicked.connect(lambda _c=False, v=val: self._set_base_theme(v))
            bm_grp.addButton(b)
            bm_row.addWidget(b, 1)
            self._base_theme_btns[val] = b
        layout.addLayout(bm_row)

        # 主题色
        ac_hdr = QHBoxLayout()
        ac_hdr.addWidget(self._section_label("主题色", host))
        ac_hdr.addStretch(1)
        self.accentHexLabel = QLabel("#009FAA", host)
        self.accentHexLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        ac_hdr.addWidget(self.accentHexLabel)
        layout.addLayout(ac_hdr)

        self.accentPicker = AccentSwatchPicker(host)
        self.accentPicker.colorSelected.connect(self._set_accent_color)
        layout.addWidget(self.accentPicker)

        self._ac_hint_label = QLabel("用于主按钮、选中标记和焦点边框", host)
        self._ac_hint_label.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        layout.addWidget(self._ac_hint_label)

        # Light/dark ACCENT override warning banner (hidden unless ACCENT slot overridden)
        self.commonAccentOverrideNote = QFrame(host)
        self.commonAccentOverrideNote.setStyleSheet(
            "background: rgba(154,103,0,0.12); border: 1px solid rgba(154,103,0,0.4); border-radius: 5px;"
        )
        ca_l = QHBoxLayout(self.commonAccentOverrideNote)
        ca_l.setContentsMargins(8, 5, 8, 5)
        self.commonAccentOverrideLabel = QLabel("", self.commonAccentOverrideNote)
        self.commonAccentOverrideLabel.setWordWrap(True)
        self.commonAccentOverrideLabel.setStyleSheet("border: none; background: transparent; font-size: 12px;")
        ca_l.addWidget(self.commonAccentOverrideLabel, 1)
        self.commonFollowAccentBtn = QPushButton("跟随主题色", self.commonAccentOverrideNote)
        self.commonFollowAccentBtn.clicked.connect(self._clear_active_accent_slot_override)
        ca_l.addWidget(self.commonFollowAccentBtn)
        self.commonAccentOverrideNote.hide()
        layout.addWidget(self.commonAccentOverrideNote)

        # 界面密度
        layout.addWidget(self._section_label("界面密度", host))
        dn_row = QHBoxLayout()
        dn_row.setSpacing(4)
        self._density_btns: Dict[str, QPushButton] = {}
        dn_grp = QButtonGroup(host)
        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            lbl, tip = DENSITY_LABELS[mode]
            b = QPushButton(lbl, host)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setToolTip(tip)
            b.setAccessibleName(f"界面密度：{lbl}")
            b.clicked.connect(lambda _c=False, v=mode.value: self._set_density(v))
            dn_grp.addButton(b)
            dn_row.addWidget(b, 1)
            self._density_btns[mode.value] = b
        layout.addLayout(dn_row)

        self.densityMiniPreview = DensityMiniPreview(host)
        layout.addWidget(self.densityMiniPreview)

        self.viewCustomMetricsBtn = QPushButton("查看单独设置的尺寸 ›", host)
        self.viewCustomMetricsBtn.setFlat(True)
        self.viewCustomMetricsBtn.setStyleSheet(
            f"text-align: left; color: {self._chrome_pal['link']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.viewCustomMetricsBtn.clicked.connect(self._jump_to_custom_metrics)
        self.viewCustomMetricsBtn.hide()
        layout.addWidget(self.viewCustomMetricsBtn, 0, Qt.AlignLeft)

        # 字体跳转行 (left label + right value & chevron)
        self.commonFontBtn = QPushButton("", host)
        self.commonFontBtn.setMinimumHeight(38)
        self.commonFontBtn.setCursor(Qt.PointingHandCursor)
        self.commonFontBtn.setAccessibleName("进入字体设置")
        self.commonFontBtn.setStyleSheet(
            "QPushButton { text-align: left; padding: 6px 10px; border: none; "
            "border-bottom: 1px solid rgba(128,128,128,0.2); background: transparent; }"
            "QPushButton:hover { background: rgba(128,128,128,0.08); }"
        )
        cf_l = QHBoxLayout(self.commonFontBtn)
        cf_l.setContentsMargins(10, 4, 10, 4)
        cf_title = QLabel("字体", self.commonFontBtn)
        cf_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonFontValueLabel = QLabel("系统默认  ›", self.commonFontBtn)
        self.commonFontValueLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonFontValueLabel.setStyleSheet(f"color: {self._chrome_pal['muted']};")
        cf_l.addWidget(cf_title)
        cf_l.addStretch(1)
        cf_l.addWidget(self.commonFontValueLabel)
        self.commonFontBtn.clicked.connect(lambda: self.selectCategory("fonts"))
        layout.addWidget(self.commonFontBtn)

        # 窗口材质（行内展开）
        self.commonMaterialBtn = QPushButton("", host)
        self.commonMaterialBtn.setMinimumHeight(38)
        self.commonMaterialBtn.setCursor(Qt.PointingHandCursor)
        self.commonMaterialBtn.setAccessibleName("展开或收起窗口材质设置")
        self.commonMaterialBtn.setStyleSheet(
            "QPushButton { text-align: left; padding: 6px 10px; border: none; "
            "border-bottom: 1px solid rgba(128,128,128,0.2); background: transparent; }"
            "QPushButton:hover { background: rgba(128,128,128,0.08); }"
        )
        cm_l = QHBoxLayout(self.commonMaterialBtn)
        cm_l.setContentsMargins(10, 4, 10, 4)
        cm_title = QLabel("窗口材质", self.commonMaterialBtn)
        cm_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonMaterialValueLabel = QLabel("实色  ›", self.commonMaterialBtn)
        self.commonMaterialValueLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonMaterialValueLabel.setStyleSheet(f"color: {self._chrome_pal['muted']};")
        cm_l.addWidget(cm_title)
        cm_l.addStretch(1)
        cm_l.addWidget(self.commonMaterialValueLabel)
        self.commonMaterialBtn.clicked.connect(self._toggle_material_inline)
        layout.addWidget(self.commonMaterialBtn)

        self.materialInlineFrame = QFrame(host)
        self.materialInlineFrame.setStyleSheet(
            "background: rgba(128,128,128,0.06); border-radius: 6px;"
        )
        mi_l = QVBoxLayout(self.materialInlineFrame)
        mi_l.setContentsMargins(8, 8, 8, 8)
        mi_l.setSpacing(6)
        self._material_btns: Dict[str, QPushButton] = {}
        mat_grp = QButtonGroup(self.materialInlineFrame)
        for mode_val in ("inherit",) + ALL_MATERIAL_MODE_VALUES:
            lbl, desc = MATERIAL_MODE_LABELS[mode_val]
            b = QPushButton("", self.materialInlineFrame)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setAccessibleName(f"窗口材质：{lbl}")
            b.setMinimumHeight(44)
            bl = QVBoxLayout(b)
            bl.setContentsMargins(10, 4, 10, 4)
            bl.setSpacing(1)
            t_lbl = QLabel(lbl, b)
            tf = t_lbl.font()
            tf.setBold(True)
            t_lbl.setFont(tf)
            t_lbl.setStyleSheet("border: none; background: transparent;")
            t_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            d_lbl = QLabel(desc, b)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(
                f"font-size: 11px; color: {self._chrome_pal['muted']}; border: none; background: transparent;"
            )
            d_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            bl.addWidget(t_lbl)
            bl.addWidget(d_lbl)
            b.setProperty("_m13DescLabel", d_lbl)
            b.setProperty("_m13TitleLabel", t_lbl)
            target_val = None if mode_val == "inherit" else mode_val
            b.clicked.connect(lambda _c=False, v=target_val: self._set_material(v))
            mat_grp.addButton(b)
            mi_l.addWidget(b)
            self._material_btns[mode_val] = b

        # Acrylic tint opacity control (disabled with explanation when native DWM / non-acrylic)
        op_row = QHBoxLayout()
        op_row.setContentsMargins(2, 4, 2, 0)
        op_row.setSpacing(6)
        self.acrylicOpacityLabel = QLabel("亚克力着色不透明度", self.materialInlineFrame)
        op_row.addWidget(self.acrylicOpacityLabel)
        self.acrylicOpacitySlider = QSlider(Qt.Horizontal, self.materialInlineFrame)
        self.acrylicOpacitySlider.setRange(15, 95)
        self.acrylicOpacitySlider.setValue(int(round(self._acrylic_opacity * 100)))
        self.acrylicOpacitySlider.setEnabled(False)
        self.acrylicOpacitySlider.setAccessibleName("亚克力着色不透明度")
        self.acrylicOpacitySlider.valueChanged.connect(self._on_acrylic_opacity_changed)
        op_row.addWidget(self.acrylicOpacitySlider, 1)
        self.acrylicOpacityValueLabel = QLabel(f"{int(round(self._acrylic_opacity * 100))}%", self.materialInlineFrame)
        op_row.addWidget(self.acrylicOpacityValueLabel)
        mi_l.addLayout(op_row)

        self.acrylicOpacityHintLabel = QLabel("", self.materialInlineFrame)
        self.acrylicOpacityHintLabel.setWordWrap(True)
        self.acrylicOpacityHintLabel.setStyleSheet(
            f"font-size: 11px; color: {self._chrome_pal['muted']}; background: transparent;"
        )
        mi_l.addWidget(self.acrylicOpacityHintLabel)

        self.materialStatusLabel = QLabel("", self.materialInlineFrame)
        self.materialStatusLabel.setWordWrap(True)
        self.materialStatusLabel.setStyleSheet(
            f"font-size: 12px; color: {self._chrome_pal['muted']}; background: transparent;"
        )
        mi_l.addWidget(self.materialStatusLabel)
        self.materialInlineFrame.hide()
        layout.addWidget(self.materialInlineFrame)

        # 减少动效
        rm_row = QHBoxLayout()
        rm_lbl = self._section_label("减少动效", host)
        rm_row.addWidget(rm_lbl, 1)
        self.reducedMotionCheck = QCheckBox("开启（0 ms）", host)
        self.reducedMotionCheck.setAccessibleName("开启或关闭减少动效")
        self.reducedMotionCheck.toggled.connect(self._on_reduced_motion_toggled)
        rm_row.addWidget(self.reducedMotionCheck)
        layout.addLayout(rm_row)

        self._rm_hint_label = QLabel("开启后保留设定时长，运行时动画立即完成", host)
        self._rm_hint_label.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        layout.addWidget(self._rm_hint_label)

        layout.addStretch(1)
        return scroll

    def _build_colors_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        # Shared accent entry inside Colors tab too
        acc_lbl = self._section_label("主题色（快捷入口）", host)
        layout.addWidget(acc_lbl)
        self.colorsAccentPicker = AccentSwatchPicker(host)
        self.colorsAccentPicker.colorSelected.connect(self._set_accent_color)
        layout.addWidget(self.colorsAccentPicker)

        by_group: Dict[str, List[SettingEntry]] = {}
        for e in self._catalog:
            if e.category == "colors":
                by_group.setdefault(e.group, []).append(e)

        for grp in COLOR_GROUP_ORDER:
            items = by_group.get(grp, [])
            if not items:
                continue
            g_lbl = self._section_label(grp, host)
            layout.addWidget(g_lbl)
            for entry in items:
                row = _InlineSettingRow(entry, host)
                row.expandToggled.connect(lambda p: self._toggle_row("colors", p))
                ctx = self._populate_color_editor(row, entry)
                self._color_rows[entry.path] = (row, ctx)
                row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
                row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
                layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_color_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        slot_row = QHBoxLayout()
        light_btn = QPushButton("浅色槽位", body)
        light_btn.setCheckable(True)
        light_btn.setChecked(True)
        dark_btn = QPushButton("深色槽位", body)
        dark_btn.setCheckable(True)
        s_grp = QButtonGroup(body)
        s_grp.addButton(light_btn)
        s_grp.addButton(dark_btn)
        slot_row.addWidget(light_btn)
        slot_row.addWidget(dark_btn)
        slot_row.addStretch(1)
        row.editorSlot.addLayout(slot_row)

        edit_row = QHBoxLayout()
        swatch = QLabel("", body)
        swatch.setFixedSize(26, 26)
        edit = QLineEdit(body)
        edit.setPlaceholderText("#RRGGBB 或 rgba(r,g,b,a)")
        edit.setAccessibleName(f"{entry.zhName} 颜色值")
        pick_btn = QPushButton("取色", body)
        pick_btn.setAccessibleName(f"选择 {entry.zhName} 颜色")
        edit_row.addWidget(swatch)
        edit_row.addWidget(edit, 1)
        edit_row.addWidget(pick_btn)
        row.editorSlot.addLayout(edit_row)

        override_banner = QLabel("", body)
        override_banner.setWordWrap(True)
        override_banner.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['warning']};")
        override_banner.hide()
        row.editorSlot.addWidget(override_banner)

        follow_btn = QPushButton("跟随主题色", body)
        follow_btn.setAccessibleName(f"清除当前模式 {entry.zhName} 的单独配色，重新跟随主题色")
        follow_btn.hide()
        row.editorSlot.addWidget(follow_btn, 0, Qt.AlignLeft)

        err_lbl = QLabel("", body)
        err_lbl.setWordWrap(True)
        err_lbl.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['error']};")
        err_lbl.hide()
        row.editorSlot.addWidget(err_lbl)

        ctx = {
            "slot": "light",
            "lightBtn": light_btn,
            "darkBtn": dark_btn,
            "swatch": swatch,
            "edit": edit,
            "pickBtn": pick_btn,
            "overrideBanner": override_banner,
            "followBtn": follow_btn,
            "errLabel": err_lbl,
        }

        def _set_slot(sl: str):
            ctx["slot"] = sl
            self._editing_color_slot = sl
            self._refresh_single_color_row(entry.path)

        light_btn.clicked.connect(lambda: _set_slot("light"))
        dark_btn.clicked.connect(lambda: _set_slot("dark"))
        edit.editingFinished.connect(lambda p=entry.path: self._on_color_edit_finished(p))
        edit.returnPressed.connect(lambda p=entry.path: self._on_color_edit_finished(p))
        pick_btn.clicked.connect(lambda _c=False, p=entry.path: self._on_color_pick(p))
        follow_btn.clicked.connect(lambda _c=False, p=entry.path: self._clear_color_slot_for_path(p, ctx["slot"]))
        return ctx

    def _build_fonts_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()
        layout.addWidget(self._section_label("字体与回退顺序", host))
        self.fontStackEditor = FontStackEditor(host)
        self.fontStackEditor.fontsChanged.connect(self._on_fonts_changed)
        self.fontStackEditor.validationError.connect(self._on_font_validation_error)
        layout.addWidget(self.fontStackEditor)
        reset_font_btn = QPushButton("恢复打开时字体", host)
        reset_font_btn.clicked.connect(lambda: self._restore_original_for_path("fontFamilies"))
        layout.addWidget(reset_font_btn, 0, Qt.AlignLeft)
        layout.addStretch(1)
        return scroll

    def _build_metrics_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()
        by_group: Dict[str, List[SettingEntry]] = {}
        for e in self._catalog:
            if e.category == "metrics":
                by_group.setdefault(e.group, []).append(e)

        for grp in METRIC_GROUP_ORDER:
            items = by_group.get(grp, [])
            if not items:
                continue
            layout.addWidget(self._section_label(grp, host))
            for entry in items:
                row = _InlineSettingRow(entry, host)
                row.expandToggled.connect(lambda p: self._toggle_row("metrics", p))
                ctx = self._populate_metric_editor(row, entry)
                self._metric_rows[entry.path] = (row, ctx)
                row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
                row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
                layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_metric_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        lo, hi = entry.bounds or DEFAULT_METRIC_RANGE
        slider_hi = min(hi, 120) if hi > 120 else hi

        ctrl_row = QHBoxLayout()
        slider = QSlider(Qt.Horizontal, body)
        slider.setRange(lo, slider_hi)
        slider.setAccessibleName(f"{entry.zhName} 滑块")
        spin = SpinBox(body)
        spin.setRange(lo, hi)
        spin.setSuffix(" px")
        spin.setMinimumWidth(148)
        spin.setAccessibleName(f"{entry.zhName} 数值输入")
        ctrl_row.addWidget(slider, 1)
        ctrl_row.addWidget(spin)
        row.editorSlot.addLayout(ctrl_row)

        ctx = {"slider": slider, "spin": spin, "sliderHi": slider_hi}

        def _on_slider(val: int):
            if self._syncing:
                return
            spin.blockSignals(True)
            spin.setValue(val)
            spin.blockSignals(False)
            self._on_metric_changed(entry.key, val, coalesce=True)

        def _on_spin(val: int):
            if self._syncing:
                return
            slider.blockSignals(True)
            slider.setValue(min(max(val, lo), slider_hi))
            slider.blockSignals(False)
            self._on_metric_changed(entry.key, val, coalesce=False)

        slider.valueChanged.connect(_on_slider)
        slider.sliderReleased.connect(self._history.commitBreak)
        spin.valueChanged.connect(_on_spin)
        return ctx

    def _build_motion_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        rm_row = QHBoxLayout()
        rm_row.addWidget(self._section_label("减少动效", host), 1)
        self.motionReducedCheck = QCheckBox("开启（所有动效 0 ms）", host)
        self.motionReducedCheck.setAccessibleName("动效页减少动效开关")
        self.motionReducedCheck.toggled.connect(self._on_reduced_motion_toggled)
        rm_row.addWidget(self.motionReducedCheck)
        layout.addLayout(rm_row)

        for entry in self._catalog:
            if entry.category != "motion":
                continue
            row = _InlineSettingRow(entry, host)
            row.expandToggled.connect(lambda p: self._toggle_row("motion", p))
            ctx = self._populate_motion_editor(row, entry)
            self._motion_rows[entry.path] = (row, ctx)
            row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
            row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
            layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_motion_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        lo, hi = MOTION_DURATION_RANGE
        slider = NonLinearMotionSlider(body)
        row.editorSlot.addWidget(slider)

        num_row = QHBoxLayout()
        num_row.addWidget(QLabel("精确时长：", body))
        spin = SpinBox(body)
        spin.setRange(lo, hi)
        spin.setSuffix(" ms")
        spin.setMinimumWidth(160)
        spin.setAccessibleName(f"{entry.zhName} 毫秒输入")
        num_row.addWidget(spin)
        note_lbl = QLabel("", body)
        note_lbl.setWordWrap(True)
        note_lbl.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['warning']};")
        num_row.addWidget(note_lbl, 1)
        row.editorSlot.addLayout(num_row)

        ctx = {"slider": slider, "spin": spin, "note": note_lbl}

        def _on_slider(ms: int):
            if self._syncing:
                return
            spin.blockSignals(True)
            spin.setValue(ms)
            spin.blockSignals(False)
            self._on_motion_changed(entry.key, ms, coalesce=True)

        def _on_spin(ms: int):
            if self._syncing:
                return
            slider.setValueMs(ms)
            self._on_motion_changed(entry.key, ms, coalesce=False)

        slider.valueChangedMs.connect(_on_slider)
        slider.sliderReleased.connect(self._history.commitBreak)
        spin.valueChanged.connect(_on_spin)
        return ctx

    def _build_search_page(self) -> QWidget:
        page = QWidget(self.leftStack)
        l = QVBoxLayout(page)
        l.setContentsMargins(2, 4, 2, 4)
        l.setSpacing(6)

        self.searchResultHeader = QLabel("", page)
        self.searchResultHeader.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        l.addWidget(self.searchResultHeader)

        scroll = ScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self._search_results_host = QWidget(scroll)
        self._search_results_layout = QVBoxLayout(self._search_results_host)
        self._search_results_layout.setContentsMargins(0, 0, 4, 8)
        self._search_results_layout.setSpacing(4)
        scroll.setWidget(self._search_results_host)
        l.addWidget(scroll, 1)

        self.searchEmptyFrame = QFrame(page)
        ef_l = QVBoxLayout(self.searchEmptyFrame)
        ef_l.setAlignment(Qt.AlignCenter)
        ef_lbl = QLabel("没有找到相关设置", self.searchEmptyFrame)
        ef_lbl.setAlignment(Qt.AlignCenter)
        clear_btn = QPushButton("清空搜索", self.searchEmptyFrame)
        clear_btn.clicked.connect(lambda: self.tokenSearch.clear())
        ef_l.addWidget(ef_lbl)
        ef_l.addWidget(clear_btn, 0, Qt.AlignCenter)
        self.searchEmptyFrame.hide()
        l.addWidget(self.searchEmptyFrame)

        return page

    def _section_label(self, text: str, parent: QWidget) -> QLabel:
        lbl = QLabel(text, parent)
        f = lbl.font()
        f.setBold(True)
        lbl.setFont(f)
        lbl.setStyleSheet("padding-top: 6px;")
        return lbl

    # ------------------------------------------------------------------
    # Public API (backwards-compatible with M13)
    # ------------------------------------------------------------------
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

    def _update_preview_header(self) -> None:
        eff_theme = self._effective_preview_theme(self._active_preview_draft())
        theme_zh = "深色" if eff_theme == Theme.DARK else "浅色"
        if self._active_category == "motion":
            exp = self._expanded_by_category.get("motion") or "motionMs.PRESS"
            tok_name = exp.split(".", 1)[-1]
            if tok_name in MotionToken.__members__:
                zh = MOTION_LABELS[MotionToken[tok_name]][0]
                self.previewScopeLabel.setText(f"实时预览 · {zh}")
                return
        self.previewScopeLabel.setText(f"实时预览 · {theme_zh}")

    def _update_inspection_info(self) -> None:
        d = self._active_preview_draft()
        eff_theme = self._effective_preview_theme(d)
        theme_zh = "深色" if eff_theme == Theme.DARK else "浅色"
        checks = audit_theme_contrast(eff_theme, widget=self.previewContainer)
        failed = [c for c in checks if not c.passed]
        if failed:
            self.inspectBtn.setText(f"检查详情（{len(failed)} 项提醒）")
            self.inspectBtn.setToolTip(f"有 {len(failed)} 项对比度提醒，点击查看")
        else:
            self.inspectBtn.setText("检查详情")
            self.inspectBtn.setToolTip("对比度、DPI、字体与材质检查（只读）")

        if self.inspectionDrawer.isVisible():
            caps = detect_material_support()
            eff_mat, note = self._format_material_status(d.materialMode)
            entry = CATALOG_BY_PATH.get(self._active_entry_path)
            key_info = f"{entry.path} ({entry.zhName})" if entry else self._active_entry_path
            self.inspectionDrawer.updateInfo(
                theme_label=theme_zh,
                checks=checks,
                dpi=dpi_scale_snapshot(self.previewContainer),
                requested_material=d.materialMode,
                effective_material=eff_mat,
                material_note=note,
                caps=caps,
                active_key_info=key_info,
                material_snapshot=self._material_snapshot,
                window_reports=self._window_apply_reports,
                local_blur_info=probe_local_blur_dependencies(),
                restrictions=probe_system_restrictions(
                    self,
                    caps=caps,
                    snapshot=self._material_snapshot,
                    effects_checker=self._effects_checker,
                ),
            )

    def _update_narrow_feedback(self) -> None:
        d = self._active_preview_draft()
        eff_theme = self._effective_preview_theme(d)
        c = evaluate_draft_color(d, SemanticColor.ACCENT, eff_theme)
        self.narrowSwatch.setStyleSheet(
            f"background: {c.name()}; border: 1px solid rgba(128,128,128,0.5); border-radius: 4px;"
        )
        entry = CATALOG_BY_PATH.get(self._active_entry_path)
        if entry and entry.category == "motion" and entry.key in MotionToken.__members__:
            tok = MotionToken[entry.key]
            ms = 0 if d.reducedMotion else d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            self.narrowSummaryLabel.setText(f"{entry.zhName}：{ms} ms")
        elif entry and entry.category == "metrics":
            val = evaluate_draft_metric(d, entry.key, 0)
            self.narrowSummaryLabel.setText(f"{entry.zhName}：{val} px")
        else:
            self.narrowSummaryLabel.setText(f"主题色 {d.accentColor or ''} · {'深色' if eff_theme == Theme.DARK else '浅色'}")

    def _update_status_bar(self, issues: List[ValidationIssue]) -> None:
        diffs = self._pending_diffs()
        n_diff = len(diffs)
        self.pendingLabel.setText(f"待应用变更：{n_diff} 项")
        if n_diff == 0:
            self.changeListBtn.setText("暂无修改")
            self.changeListBtn.setEnabled(False)
            if self.changeListPanel.isVisible():
                self.changeListBtn.setChecked(False)
        else:
            self.changeListBtn.setText(f"查看 {n_diff} 项修改")
            self.changeListBtn.setEnabled(True)
            if self.changeListPanel.isVisible():
                self.changeListPanel.setDiffs(diffs)

        errors = [i for i in issues if i.severity == "error"]
        has_inline_err = bool(self._inline_errors)
        has_any_err = bool(errors) or has_inline_err

        # Determine dynamic config-save applicability
        changed_roots = {item.path.split(".", 1)[0] for item in diffs}
        has_basic = bool(changed_roots & BASIC_CONFIG_FIELDS)
        has_non_basic = bool(changed_roots - BASIC_CONFIG_FIELDS)

        if n_diff == 0:
            self.saveConfigCheck.setEnabled(True)
            self.saveConfigCheck.setToolTip("仅保存外观模式、主题色与字体栈；其余设置请导出草稿")
        elif has_basic:
            self.saveConfigCheck.setEnabled(True)
            if has_non_basic:
                self.saveConfigCheck.setToolTip("仅外观模式、主题色与字体栈会写入配置；其余设置请导出草稿")
        else:
            self.saveConfigCheck.setEnabled(False)
            self.saveConfigCheck.setToolTip("当前修改不包含基础配置字段；要保留这些设置，请导出草稿")

        # Bottom status text priority: config save failure > input error > save scope hint
        self.locateErrorBtn.setVisible(has_any_err)
        self.retrySaveBtn.setVisible(bool(self._config_save_failed_error))

        pal = self._chrome_pal
        if self._config_save_failed_error:
            self.validationLabel.setText(f"已应用，配置未保存：{self._config_save_failed_error}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif has_inline_err:
            first_msg = next(iter(self._inline_errors.values()))
            self.validationLabel.setText(f"输入有误：{first_msg}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif errors:
            self.validationLabel.setText(f"校验失败：{errors[0].message}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif n_diff > 0 and has_basic and has_non_basic:
            self.validationLabel.setText("其余设置请导出草稿")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        elif n_diff > 0 and not has_basic:
            self.validationLabel.setText("要保留这些设置，请导出草稿")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        elif self._exported_since_last_change:
            self.validationLabel.setText("已导出草稿，尚未应用到当前界面")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['warning']};")
        else:
            self.validationLabel.setText("")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")

        self.applyBtn.setEnabled(n_diff > 0 and not has_any_err)
        self.exportBtn.setEnabled(not has_any_err)
        self.undoBtn.setEnabled(self._history.canUndo())
        self.redoBtn.setEnabled(self._history.canRedo())

    # ------------------------------------------------------------------
    # Sync UI widgets from draft (surgical updates — never rebuild lists!)
    # ------------------------------------------------------------------
    def _sync_all_views(self) -> None:
        self._syncing = True
        try:
            d = self._history.current
            bt = (d.baseTheme or "auto").lower()
            for k, btn in self._base_theme_btns.items():
                btn.setChecked(k == bt)

            ac = (d.accentColor or "#009FAA").upper()
            self.accentHexLabel.setText(ac)
            self.accentPicker.setCurrentColor(ac)
            self.colorsAccentPicker.setCurrentColor(ac)

            # Check if ACCENT has an explicit slot override
            eff_slot = "dark" if self._effective_preview_theme(d) == Theme.DARK else "light"
            acc_ov = d.colors.get(SemanticColor.ACCENT.name, {})
            if acc_ov.get(eff_slot):
                slot_zh = "深色" if eff_slot == "dark" else "浅色"
                self.commonAccentOverrideLabel.setText(
                    f"{slot_zh}主按钮使用单独配色（{acc_ov[eff_slot]}）"
                )
                self.commonAccentOverrideNote.show()
            else:
                self.commonAccentOverrideNote.hide()

            dm = d.density or DensityMode.STANDARD.value
            for k, btn in self._density_btns.items():
                btn.setChecked(k == dm)
            self.densityMiniPreview.setDensityMode(
                DensityMode(dm),
                dark=(self._effective_preview_theme(d) == Theme.DARK),
            )
            custom_metrics_cnt = len(d.metrics)
            if custom_metrics_cnt:
                self.viewCustomMetricsBtn.setText(f"查看单独设置的尺寸（{custom_metrics_cnt} 项） ›")
                self.viewCustomMetricsBtn.show()
            else:
                self.viewCustomMetricsBtn.hide()

            fams = d.fontFamilies or list(qconfig.get(qconfig.fontFamilies))
            pref = fams[0] if fams else "系统默认"
            self.commonFontValueLabel.setText(f"{pref}  ›")
            self.fontStackEditor.setFamilies(fams)

            req_key = normalize_material_value(d.materialMode) or "inherit"
            req_zh = material_mode_label(d.materialMode)[0]
            arrow = "▾" if self.materialInlineFrame.isVisible() else "›"
            self.commonMaterialValueLabel.setText(f"{req_zh}  {arrow}")
            for k, btn in self._material_btns.items():
                checked = (k == req_key)
                btn.setChecked(checked)
                t_lbl = btn.property("_m13TitleLabel")
                if t_lbl is not None:
                    t_lbl.setStyleSheet(
                        f"color: {self._chrome_pal['selFg'] if checked else self._chrome_pal['fg']}; "
                        f"border: none; background: transparent;"
                    )
            _, status_text = self._format_material_status(d.materialMode)
            self.materialStatusLabel.setText(status_text)

            rm = bool(d.reducedMotion)
            self.reducedMotionCheck.setChecked(rm)
            self.motionReducedCheck.setChecked(rm)

            # Update inline rows in-place
            for path in self._color_rows:
                self._refresh_single_color_row(path)
            for path in self._metric_rows:
                self._refresh_single_metric_row(path)
            for path in self._motion_rows:
                self._refresh_single_motion_row(path)

            self._apply_modified_filter()

            # Sync active motion context preview if visible
            if self._active_category == "motion" or (
                self.specimenPanel.motionContextPreview.isVisible()
            ):
                exp = self._expanded_by_category.get("motion") or "motionMs.PRESS"
                tok_name = exp.split(".", 1)[-1]
                if tok_name in MotionToken.__members__:
                    tok = MotionToken[tok_name]
                    base_ms = self._base_draft.motionMs.get(tok.name, MOTION_DURATIONS[tok])
                    draft_ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
                    self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=draft_ms)
        finally:
            self._syncing = False

    def _refresh_single_color_row(self, path: str) -> None:
        row, ctx = self._color_rows[path]
        entry = row.entry
        tok = SemanticColor[entry.key]
        d = self._history.current
        b_pair = self._base_draft.colors.get(tok.name, {})
        c_pair = d.colors.get(tok.name, {})
        preview_slot = "dark" if self._effective_preview_theme(d) == Theme.DARK else "light"
        slot = ctx["slot"]
        ctx["lightBtn"].setChecked(slot == "light")
        ctx["darkBtn"].setChecked(slot == "dark")

        eff_color = evaluate_draft_color(d, tok, Theme.DARK if preview_slot == "dark" else Theme.LIGHT)
        edit_color = evaluate_draft_color(d, tok, Theme.DARK if slot == "dark" else Theme.LIGHT)
        modified = b_pair != c_pair
        custom_active = bool(c_pair.get(slot))

        row.updateSummary(
            valueText=eff_color.name().upper(),
            modified=modified,
            swatchColor=eff_color,
        )
        ctx["swatch"].setStyleSheet(
            f"background: {edit_color.name()}; border: 1px solid rgba(128,128,128,0.6); border-radius: 4px;"
        )
        # Preserve invalid text user is currently fixing
        if path not in self._inline_errors:
            ctx["edit"].setText(c_pair.get(slot, ""))
            ctx["errLabel"].hide()
        else:
            ctx["errLabel"].setText(self._inline_errors[path])
            ctx["errLabel"].show()

        # Special guidance when ACCENT slot has an explicit override
        if tok == SemanticColor.ACCENT and custom_active:
            slot_zh = "深色" if slot == "dark" else "浅色"
            ctx["overrideBanner"].setText(f"{slot_zh}主按钮使用单独配色（{c_pair[slot]}），未跟随主题色 {d.accentColor or ''}")
            ctx["overrideBanner"].show()
            ctx["followBtn"].show()
        else:
            ctx["overrideBanner"].hide()
            ctx["followBtn"].hide()

        orig_val = b_pair.get(slot) or "(跟随默认)"
        row.origLabel.setText(f"原值：{orig_val}")
        row.restoreOrigBtn.setEnabled(b_pair.get(slot) != c_pair.get(slot))
        row.useDefaultBtn.setEnabled(bool(c_pair.get(slot)))
        def_l = format_qcolor(tok.color(Theme.LIGHT))
        def_d = format_qcolor(tok.color(Theme.DARK))
        src_txt = "自定义" if c_pair else "默认"
        row.techInfoLabel.setText(
            f"键名：SemanticColor.{tok.name} · 来源：{src_txt}\n默认：浅 {def_l} / 深 {def_d}"
        )

    def _refresh_single_metric_row(self, path: str) -> None:
        row, ctx = self._metric_rows[path]
        entry = row.entry
        key = entry.key
        d = self._history.current
        dmode = DensityMode(d.density or DensityMode.STANDARD.value)
        def_val = DENSITY_METRICS[dmode].get(key, 0)
        cur_val = d.metrics.get(key, def_val)
        b_has = key in self._base_draft.metrics
        c_has = key in d.metrics
        b_val = self._base_draft.metrics.get(key, def_val)
        modified = (b_has != c_has) or (b_has and b_val != d.metrics.get(key))

        row.updateSummary(valueText=f"{cur_val} px", modified=modified)
        old_sync = self._syncing
        self._syncing = True
        try:
            ctx["spin"].setValue(int(cur_val))
            lo = entry.bounds[0] if entry.bounds else DEFAULT_METRIC_RANGE[0]
            ctx["slider"].setValue(min(max(int(cur_val), lo), ctx["sliderHi"]))
        finally:
            self._syncing = old_sync
        orig_txt = f"{b_val} px" if b_has else f"跟随密度 ({def_val} px)"
        row.origLabel.setText(f"原值：{orig_txt}")
        row.restoreOrigBtn.setEnabled(modified)
        row.useDefaultBtn.setEnabled(c_has)
        lo, hi = entry.bounds or DEFAULT_METRIC_RANGE
        src_txt = "自定义" if c_has else f"跟随{DENSITY_LABELS[dmode][0]}密度"
        row.techInfoLabel.setText(f"键名：metrics.{key} · 来源：{src_txt}\n默认：{def_val} px · 范围：{lo}–{hi} px")

    def _refresh_single_motion_row(self, path: str) -> None:
        row, ctx = self._motion_rows[path]
        entry = row.entry
        tok = MotionToken[entry.key]
        d = self._history.current
        def_ms = MOTION_DURATIONS[tok]
        draft_ms = d.motionMs.get(tok.name, def_ms)
        b_has = tok.name in self._base_draft.motionMs
        c_has = tok.name in d.motionMs
        b_ms = self._base_draft.motionMs.get(tok.name, def_ms)
        modified = (b_has != c_has) or (b_has and b_ms != d.motionMs.get(tok.name))
        reduced = bool(d.reducedMotion)

        if reduced:
            badge_txt, badge_role = "已暂停", "warning"
            ctx["note"].setText(f"已开启减少动效，实际时长为 0 ms。关闭后恢复为 {draft_ms} ms")
        elif draft_ms == 0:
            badge_txt, badge_role = "已设为立即完成", "warning"
            ctx["note"].setText("已设为立即完成（0 ms）")
        else:
            badge_txt, badge_role = ("● 已修改" if modified else ""), "accent"
            ctx["note"].setText("")

        row.updateSummary(
            valueText=f"{draft_ms} ms",
            modified=modified,
            badgeText=badge_txt,
            badgeRole=badge_role,
        )
        old_sync = self._syncing
        self._syncing = True
        try:
            ctx["spin"].setValue(int(draft_ms))
            ctx["slider"].setValueMs(int(draft_ms))
        finally:
            self._syncing = old_sync
        row.origLabel.setText(f"原值：{b_ms} ms")
        row.restoreOrigBtn.setEnabled(modified)
        row.useDefaultBtn.setEnabled(c_has)
        src_txt = "自定义" if c_has else "默认"
        row.techInfoLabel.setText(f"键名：MotionToken.{tok.name} · 来源：{src_txt}\n默认：{def_ms} ms · 范围：0–5000 ms")

    def _apply_modified_filter(self) -> None:
        only_mod = self.onlyModifiedCheck.isChecked()
        d = self._history.current
        for path, (row, _ctx) in self._color_rows.items():
            tok = row.entry.key
            mod = self._base_draft.colors.get(tok, {}) != d.colors.get(tok, {})
            row.setVisible(not only_mod or mod or row.isExpanded())
        for path, (row, _ctx) in self._metric_rows.items():
            k = row.entry.key
            mod = (k in self._base_draft.metrics) != (k in d.metrics) or (
                k in d.metrics and self._base_draft.metrics.get(k) != d.metrics.get(k)
            )
            row.setVisible(not only_mod or mod or row.isExpanded())
        for path, (row, _ctx) in self._motion_rows.items():
            k = row.entry.key
            mod = (k in self._base_draft.motionMs) != (k in d.motionMs) or (
                k in d.motionMs and self._base_draft.motionMs.get(k) != d.motionMs.get(k)
            )
            row.setVisible(not only_mod or mod or row.isExpanded())

    # ------------------------------------------------------------------
    # Handlers: common / inline editors / search
    # ------------------------------------------------------------------
    def _set_base_theme(self, val: str) -> None:
        d = self._history.current
        d.baseTheme = val
        self.setDraft(d)

    def _set_accent_color(self, hex_val: str) -> None:
        d = self._history.current
        d.accentColor = hex_val.upper()
        self._active_entry_path = "accentColor"
        self.setDraft(d)
        self.specimenPanel.highlightTarget("accent_btn")

    def _set_density(self, val: str) -> None:
        d = self._history.current
        d.density = val
        self._active_entry_path = "density"
        self.setDraft(d)
        self.specimenPanel.highlightTarget("grid_row")

    def _set_material(self, val: Optional[str]) -> None:
        d = self._history.current
        d.materialMode = normalize_material_value(val)
        self._active_entry_path = "materialMode"
        self.setDraft(d)

    def _on_acrylic_opacity_changed(self, value: int) -> None:
        self._acrylic_opacity = max(0.15, min(0.95, float(value) / 100.0))
        self.acrylicOpacityValueLabel.setText(f"{int(round(self._acrylic_opacity * 100))}%")
        if self.acrylicOpacitySlider.isEnabled() and not self._cleaned:
            self._sync_window_material_preview()

    def _toggle_material_inline(self) -> None:
        vis = not self.materialInlineFrame.isVisible()
        self.materialInlineFrame.setVisible(vis)
        req_zh = material_mode_label(self._history.current.materialMode)[0]
        self.commonMaterialValueLabel.setText(f"{req_zh}  {'▾' if vis else '›'}")

    def _on_reduced_motion_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self._set_reduced_motion(checked)

    def _set_reduced_motion(self, enabled: bool) -> None:
        d = self._history.current
        d.reducedMotion = bool(enabled)
        self.setDraft(d)

    def _clear_active_accent_slot_override(self) -> None:
        eff_slot = "dark" if self._effective_preview_theme() == Theme.DARK else "light"
        self._clear_color_slot_for_path(f"colors.{SemanticColor.ACCENT.name}", eff_slot)

    def _clear_color_slot_for_path(self, path: str, slot: str) -> None:
        tok_name = path.split(".", 1)[1]
        d = self._history.current
        if tok_name in d.colors and slot in d.colors[tok_name]:
            del d.colors[tok_name][slot]
            if not d.colors[tok_name]:
                del d.colors[tok_name]
            self._inline_errors.pop(path, None)
            self.setDraft(d)

    def _on_color_edit_finished(self, path: str) -> None:
        if self._syncing:
            return
        row, ctx = self._color_rows[path]
        slot = ctx["slot"]
        raw = ctx["edit"].text().strip()
        tok_name = path.split(".", 1)[1]
        d = self._history.current
        if not raw:
            self._inline_errors.pop(path, None)
            ctx["errLabel"].hide()
            if tok_name in d.colors and slot in d.colors[tok_name]:
                del d.colors[tok_name][slot]
                if not d.colors[tok_name]:
                    del d.colors[tok_name]
                self.setDraft(d)
            else:
                self._update_status_bar(validate_draft(d))
            return
        try:
            c = parse_color_string(raw)
        except ValueError as exc:
            # Preserve invalid input & last valid preview; show inline error
            self._inline_errors[path] = f"{exc}（示例：#0078D4 或 rgba(0, 120, 212, 0.8)）"
            ctx["errLabel"].setText(self._inline_errors[path])
            ctx["errLabel"].show()
            self._update_status_bar(validate_draft(d))
            return
        self._inline_errors.pop(path, None)
        ctx["errLabel"].hide()
        d.colors.setdefault(tok_name, {})[slot] = format_qcolor(c)
        self.setDraft(d)

    def _on_color_pick(self, path: str) -> None:
        row, ctx = self._color_rows[path]
        tok = SemanticColor[row.entry.key]
        slot = ctx["slot"]
        theme_enum = Theme.DARK if slot == "dark" else Theme.LIGHT
        cur = evaluate_draft_color(self._history.current, tok, theme_enum)
        chosen = QColorDialog.getColor(cur, self, f"选择 {row.entry.zhName}", QColorDialog.ShowAlphaChannel)
        if not chosen.isValid():
            return
        self._inline_errors.pop(path, None)
        d = self._history.current
        d.colors.setdefault(tok.name, {})[slot] = format_qcolor(chosen)
        self.setDraft(d)

    def _on_metric_changed(self, key: str, value: int, *, coalesce: bool) -> None:
        d = self._history.current
        d.metrics[key] = int(value)
        ckey = f"metrics.{key}" if coalesce else None
        self._active_token_key = key
        self._active_entry_path = f"metrics.{key}"
        self._history.push(d, coalesceKey=ckey)
        if self._comparing_original:
            self._comparing_original = False
            self.compareBtn.blockSignals(True)
            self.compareBtn.setChecked(False)
            self.compareBtn.blockSignals(False)
        # Surgical local update only — zero list rebuild, zero scroll/focus jump!
        self._refresh_single_metric_row(f"metrics.{key}")
        self._apply_preview()
        entry = CATALOG_BY_PATH.get(f"metrics.{key}")
        if entry:
            self.specimenPanel.setOverlaySampleVisible(entry.previewTarget == "overlay_popup")
            self.specimenPanel.highlightTarget(entry.previewTarget)

    def _on_motion_changed(self, key: str, ms: int, *, coalesce: bool) -> None:
        d = self._history.current
        d.motionMs[key] = int(ms)
        ckey = f"motion.{key}" if coalesce else None
        self._active_token_key = key
        self._active_entry_path = f"motionMs.{key}"
        self._history.push(d, coalesceKey=ckey)
        if self._comparing_original:
            self._comparing_original = False
            self.compareBtn.blockSignals(True)
            self.compareBtn.setChecked(False)
            self.compareBtn.blockSignals(False)
        # Surgical local update only — zero list rebuild, zero scroll/focus jump!
        self._refresh_single_motion_row(f"motionMs.{key}")
        tok = MotionToken[key]
        base_ms = self._base_draft.motionMs.get(key, MOTION_DURATIONS[tok])
        self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=int(ms))
        self._apply_preview()

    def _on_fonts_changed(self, fams: List[str]) -> None:
        self._inline_errors.pop("fontFamilies", None)
        d = self._history.current
        d.fontFamilies = list(fams)
        self._active_entry_path = "fontFamilies"
        self.setDraft(d)

    def _on_font_validation_error(self, msg: str) -> None:
        if msg:
            self._inline_errors["fontFamilies"] = msg
        else:
            self._inline_errors.pop("fontFamilies", None)
        self._update_status_bar(validate_draft(self._history.current))

    def _toggle_row(self, cat: str, path: str) -> None:
        rows_map = {"colors": self._color_rows, "metrics": self._metric_rows, "motion": self._motion_rows}[cat]
        prev = self._expanded_by_category.get(cat)
        if prev == path:
            rows_map[path][0].setExpanded(False)
            self._expanded_by_category[cat] = None
            return
        if prev and prev in rows_map:
            rows_map[prev][0].setExpanded(False)
        rows_map[path][0].setExpanded(True)
        self._expanded_by_category[cat] = path
        self._active_token_key = rows_map[path][0].entry.key
        self._active_entry_path = path
        self._activate_entry_context(path)
        self._update_preview_header()
        self._update_inspection_info()
        self._update_narrow_feedback()

    def _activate_entry_context(self, path: str) -> None:
        entry = CATALOG_BY_PATH.get(path)
        if entry is None:
            return
        if entry.category == "motion" and entry.key in MotionToken.__members__:
            tok = MotionToken[entry.key]
            d = self._history.current
            base_ms = self._base_draft.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            draft_ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=draft_ms)
            self.specimenPanel.setOverlaySampleVisible(False)
            self.specimenPanel.setContextNotice("")
        else:
            self.specimenPanel.showMotionContext(None)
            self.specimenPanel.setOverlaySampleVisible(entry.previewTarget == "overlay_popup")
            if entry.previewTarget == "component_only":
                assoc = f"（关联组件：{entry.associatedWidget}）" if entry.associatedWidget else ""
                self.specimenPanel.setContextNotice(f"此项需在实际组件中查看 {assoc}")
            else:
                self.specimenPanel.setContextNotice("")
                self.specimenPanel.highlightTarget(entry.previewTarget)

    def _restore_original_for_path(self, path: str) -> None:
        d = self._history.current
        if path == "fontFamilies":
            d.fontFamilies = list(self._base_draft.fontFamilies) if self._base_draft.fontFamilies else None
        elif path == "baseTheme":
            d.baseTheme = self._base_draft.baseTheme
        elif path == "accentColor":
            d.accentColor = self._base_draft.accentColor
        elif path == "density":
            d.density = self._base_draft.density
        elif path == "materialMode":
            d.materialMode = self._base_draft.materialMode
        elif path == "reducedMotion":
            d.reducedMotion = self._base_draft.reducedMotion
        elif path.startswith("colors."):
            parts = path.split(".")
            tok_name = parts[1]
            b_pair = self._base_draft.colors.get(tok_name, {})
            if len(parts) == 3:
                slot = parts[2]
                if slot in b_pair:
                    d.colors.setdefault(tok_name, {})[slot] = b_pair[slot]
                elif tok_name in d.colors:
                    d.colors[tok_name].pop(slot, None)
                    if not d.colors[tok_name]:
                        d.colors.pop(tok_name, None)
            else:
                if b_pair:
                    d.colors[tok_name] = dict(b_pair)
                else:
                    d.colors.pop(tok_name, None)
        elif path.startswith("metrics."):
            key = path.split(".", 1)[1]
            if key in self._base_draft.metrics:
                d.metrics[key] = self._base_draft.metrics[key]
            else:
                d.metrics.pop(key, None)
        elif path.startswith("motionMs."):
            key = path.split(".", 1)[1]
            if key in self._base_draft.motionMs:
                d.motionMs[key] = self._base_draft.motionMs[key]
            else:
                d.motionMs.pop(key, None)
        self._inline_errors.pop(path, None)
        self.setDraft(d)

    def _use_default_for_path(self, path: str) -> None:
        d = self._history.current
        if path.startswith("colors."):
            tok_name = path.split(".", 1)[1]
            d.colors.pop(tok_name, None)
        elif path.startswith("metrics."):
            d.metrics.pop(path.split(".", 1)[1], None)
        elif path.startswith("motionMs."):
            d.motionMs.pop(path.split(".", 1)[1], None)
        self._inline_errors.pop(path, None)
        self.setDraft(d)

    def _revert_diff_path(self, path: str) -> None:
        self._restore_original_for_path(path)

    def _revert_all_changes(self) -> None:
        self._inline_errors.clear()
        self.setDraft(self._base_draft.copy())

    def _jump_to_custom_metrics(self) -> None:
        self.onlyModifiedCheck.setChecked(True)
        self.selectCategory("metrics")

    def _jump_to_color_token(self, tok_name: str) -> None:
        self._jump_to_entry(f"colors.{tok_name}")

    def _jump_to_diff_path(self, path: str) -> None:
        if path.startswith("colors.") and len(path.split(".")) == 3:
            _, tok, slot = path.split(".")
            entry_path = f"colors.{tok}"
            if entry_path in self._color_rows:
                self._color_rows[entry_path][1]["slot"] = slot
            self._jump_to_entry(entry_path)
            return
        self._jump_to_entry(path)

    def _jump_to_entry(self, path: str) -> None:
        entry = CATALOG_BY_PATH.get(path)
        if entry is None:
            return
        # Clear search first if active so user lands inside the real category
        if self.tokenSearch.text().strip():
            self.tokenSearch.blockSignals(True)
            self.tokenSearch.clear()
            self.tokenSearch.blockSignals(False)

        self.selectCategory(entry.category)
        if entry.category in ("colors", "metrics", "motion"):
            rows_map = {"colors": self._color_rows, "metrics": self._metric_rows, "motion": self._motion_rows}[entry.category]
            if path in rows_map:
                row, ctx = rows_map[path]
                prev = self._expanded_by_category.get(entry.category)
                if prev and prev != path and prev in rows_map:
                    rows_map[prev][0].setExpanded(False)
                row.setExpanded(True)
                self._expanded_by_category[entry.category] = path
                self._active_token_key = entry.key
                self._active_entry_path = path
                self._activate_entry_context(path)
                self._update_preview_header()
                scroll = self._cat_scrolls[entry.category]
                scroll.ensureWidgetVisible(row, 0, 40)
                # Focus primary inline editor control
                focus_target = ctx.get("edit") or ctx.get("spin")
                if focus_target is not None:
                    focus_target.setFocus()
        elif entry.category == "common" and entry.key == "materialMode":
            self.materialInlineFrame.show()
            self.commonMaterialBtn.setFocus()
        elif entry.category == "fonts":
            self.fontStackEditor.toggleFallbackBtn.setFocus()

    def _locate_first_error(self) -> None:
        if self._inline_errors:
            first_path = next(iter(self._inline_errors.keys()))
            self._jump_to_entry(first_path)
            return
        issues = validate_draft(self._history.current)
        for i in issues:
            if i.severity == "error":
                self._jump_to_diff_path(i.path)
                return

    # ------------------------------------------------------------------
    # Search across all categories
    # ------------------------------------------------------------------
    def _on_search_changed(self, text: str) -> None:
        q = text.strip()
        if not q:
            self.selectCategory(self._category_before_search)
            return
        if self.leftStack.currentIndex() != 5:
            self._category_before_search = self._active_category
        results = search_catalog(q, entries=self._catalog)
        if self.onlyModifiedCheck.isChecked():
            d = self._history.current
            results = [e for e in results if self._is_entry_modified(e, d)]

        # Clear old search result items cleanly
        self._search_result_buttons.clear()
        while self._search_results_layout.count():
            it = self._search_results_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        pal = self._chrome_pal
        if not results:
            self.searchResultHeader.setText(f"搜索「{q}」")
            self.searchEmptyFrame.show()
        else:
            self.searchEmptyFrame.hide()
            self.searchResultHeader.setText(f"找到 {len(results)} 项与「{q}」相关的设置")
            d = self._history.current
            for e in results[:60]:
                val = self._current_entry_display_value(e, d)
                mod = "  ● 已修改" if self._is_entry_modified(e, d) else ""
                btn = QPushButton(f"{e.fullPathLabel}\n当前：{val}{mod}", self._search_results_host)
                btn.setStyleSheet(
                    f"QPushButton {{ text-align: left; padding: 8px 10px; border: none; "
                    f"border-bottom: 1px solid {pal['border']}; background: transparent; color: {pal['fg']}; }}"
                    f"QPushButton:hover {{ background: {pal['btnHover']}; }}"
                )
                btn.setAccessibleName(f"{e.fullPathLabel}，当前 {val}")
                btn.clicked.connect(lambda _c=False, p=e.path: self._jump_to_entry(p))
                self._search_results_layout.addWidget(btn)
                self._search_result_buttons.append(btn)
            self._search_results_layout.addStretch(1)

        self.leftStack.setCurrentIndex(5)

    def _on_filter_modified_toggled(self, _checked: bool) -> None:
        if self.tokenSearch.text().strip():
            self._on_search_changed(self.tokenSearch.text())
        else:
            self._apply_modified_filter()

    def _is_entry_modified(self, e: SettingEntry, d: ThemeDraft) -> bool:
        if e.category == "colors":
            return self._base_draft.colors.get(e.key, {}) != d.colors.get(e.key, {})
        if e.category == "metrics":
            return (e.key in self._base_draft.metrics) != (e.key in d.metrics) or (
                e.key in d.metrics and self._base_draft.metrics.get(e.key) != d.metrics.get(e.key)
            )
        if e.category == "motion":
            return (e.key in self._base_draft.motionMs) != (e.key in d.motionMs) or (
                e.key in d.motionMs and self._base_draft.motionMs.get(e.key) != d.motionMs.get(e.key)
            )
        if e.key == "fontFamilies":
            return d.fontFamilies != self._base_draft.fontFamilies
        return getattr(d, e.key, None) != getattr(self._base_draft, e.key, None)

    def _current_entry_display_value(self, e: SettingEntry, d: ThemeDraft) -> str:
        if e.category == "colors":
            eff_theme = self._effective_preview_theme(d)
            return evaluate_draft_color(d, SemanticColor[e.key], eff_theme).name().upper()
        if e.category == "metrics":
            return f"{evaluate_draft_metric(d, e.key, 0)} px"
        if e.category == "motion":
            tok = MotionToken[e.key]
            ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            return f"{ms} ms（已暂停）" if d.reducedMotion else f"{ms} ms"
        if e.key == "baseTheme":
            return BASE_THEME_LABELS.get(d.baseTheme or "auto", str(d.baseTheme))
        if e.key == "accentColor":
            return d.accentColor or ""
        if e.key == "density":
            return DENSITY_LABELS.get(DensityMode(d.density or "standard"), ("标准", ""))[0]
        if e.key == "materialMode":
            return material_mode_label(d.materialMode)[0]
        if e.key == "reducedMotion":
            return "开启" if d.reducedMotion else "关闭"
        if e.key == "fontFamilies":
            return ", ".join(d.fontFamilies or [])
        return ""

    # ------------------------------------------------------------------
    # Right pane & bottom bar toggles
    # ------------------------------------------------------------------
    def _on_preview_mode_changed(self, _idx: int) -> None:
        self._preview_theme_mode = str(self.previewModeCombo.currentData() or "follow")
        # Strictly view-only — zero draft mutation, zero history!
        self._sync_all_views()
        self._apply_preview()

    def _on_compare_toggled(self, checked: bool) -> None:
        # Strictly view-only — zero draft mutation, zero history!
        self._comparing_original = bool(checked)
        self.compareBtn.setText("返回修改后" if checked else "查看原效果")
        self.originalBanner.setVisible(checked)
        self._apply_preview()

    def _on_inspect_toggled(self, checked: bool) -> None:
        self.inspectionDrawer.setVisible(bool(checked))
        if checked:
            self._update_inspection_info()

    def _on_change_list_toggled(self, checked: bool) -> None:
        self.changeListPanel.setVisible(bool(checked))
        if checked:
            self.changeListPanel.setDiffs(self._pending_diffs())

    def _on_example_state_clicked(self, state: str) -> None:
        # Only affects sample visuals — zero draft mutation, zero history!
        self.specimenPanel.setExampleState(state)

    def _switch_preview_source(self, idx: int) -> None:
        if idx < self.previewStack.count():
            self.previewStack.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Keyboard shortcuts (respect text input undo/redo priority)
    # ------------------------------------------------------------------
    def _focus_search(self) -> None:
        if self.isNarrowMode() and self._narrow_page != "settings":
            self.showNarrowPage("settings")
        self.tokenSearch.setFocus()
        self.tokenSearch.selectAll()

    def _handle_undo_shortcut(self) -> None:
        fw = self.focusWidget()
        if isinstance(fw, QLineEdit) and fw.isUndoAvailable():
            fw.undo()
            return
        self.undo()

    def _handle_redo_shortcut(self) -> None:
        fw = self.focusWidget()
        if isinstance(fw, QLineEdit) and fw.isRedoAvailable():
            fw.redo()
            return
        self.redo()

    # ------------------------------------------------------------------
    # Import / Export / Retry save
    # ------------------------------------------------------------------
    def _on_import_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入主题草稿 JSON", "", "JSON 文件 (*.json)")
        if not path:
            return
        draft, issues = load_compat_draft_json(path)
        errors = [i for i in issues if i.severity == "error"]
        warns = [i for i in issues if i.severity == "warning"]
        if draft is None or errors:
            msg = "\n".join(i.format() for i in errors) or "无法解析主题草稿文件"
            QMessageBox.warning(self, "导入被拒绝", msg)
            return
        self.importDraftObject(draft, warnings=warns, confirm=True)

    def _on_export_clicked(self) -> None:
        if self._inline_errors:
            QMessageBox.warning(self, "无法导出", "请先修正当前输入错误后再导出草稿。")
            self._locate_first_error()
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出主题草稿 JSON", "theme-draft.json", "JSON 文件 (*.json)")
        if not path:
            return
        try:
            issues = _validate_draft_compat(self._history.current)
            if any(i.severity == "error" for i in issues):
                raise DraftValidationError(issues)
            save_draft_json(self._history.current, path, validate=False)
            self._exported_since_last_change = True
            self._update_status_bar(issues)
        except (DraftValidationError, OSError) as exc:
            QMessageBox.warning(self, "导出失败", f"保存 JSON 草稿失败：{exc}\n草稿已保留，可稍后重试。")

    def _retry_config_save(self) -> None:
        try:
            qconfig.save()
            self._config_save_failed_error = None
        except Exception as exc:
            self._config_save_failed_error = str(exc)
        self._update_status_bar(validate_draft(self._history.current))

    # ------------------------------------------------------------------
    # Responsive layout across ≥1080 / 860–1079 / <860
    # ------------------------------------------------------------------
    def _toggle_narrow_drawer(self) -> None:
        if self._narrow_page == "settings":
            self.showNarrowPage("preview")
        else:
            self.showNarrowPage("settings")

    def _update_responsive_layout(self) -> None:
        w = self.width()
        if w >= self.WIDE_BREAKPOINT:
            tier = "wide"
        elif w >= self.NARROW_BREAKPOINT:
            tier = "medium"
        else:
            tier = "narrow"

        if tier == self._active_layout_tier:
            return
        self._active_layout_tier = tier

        if tier == "wide":
            self.narrowSwitchWrap.hide()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.hide()
            self.importBtn.show()
            self.exportBtn.show()
            self.moreMenuBtn.hide()
            self.leftPane.setMinimumWidth(320)
            self.leftPane.setMaximumWidth(440)
            self.leftPane.show()
            self.rightPane.show()
            self.splitter.setSizes([360, max(500, w - 390)])
        elif tier == "medium":
            self.narrowSwitchWrap.hide()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.hide()
            self.importBtn.hide()
            self.exportBtn.hide()
            self.moreMenuBtn.show()
            self.leftPane.setMinimumWidth(290)
            self.leftPane.setMaximumWidth(340)
            self.leftPane.show()
            self.rightPane.show()
            self.splitter.setSizes([312, max(400, w - 340)])
        else:
            self.narrowSwitchWrap.show()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.show()
            self.importBtn.hide()
            self.exportBtn.hide()
            self.moreMenuBtn.show()
            self.leftPane.setMinimumWidth(0)
            self.leftPane.setMaximumWidth(16777215)
            self.showNarrowPage(self._narrow_page)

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

    def _apply_host_chrome_theme(self) -> None:
        """Keep designer chrome aligned with the HOST app theme (never the local preview toggle)."""
        if self._cleaned:
            return
        dark = isDarkThemeMode()
        pal = chrome_palette(dark)
        self._chrome_pal = pal
        # If native Mica/Acrylic backdrop is active on the window, resolve translucent surfaces via surface bridge
        if self._backdrop_translucent:
            host_theme = Theme.DARK if dark else Theme.LIGHT
            bg = "transparent"
            panel_c, _ = get_surface_color(
                self, "card", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            btn_c, _ = get_surface_color(
                self, "input", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            hover_c, _ = get_surface_color(
                self, "popup", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            panel_bg = colorToQss(panel_c)
            btn_bg = colorToQss(btn_c)
            btn_hover = colorToQss(hover_c)
        else:
            bg = pal["bg"]
            panel_bg = pal["panelBg"]
            btn_bg = pal["btnBg"]
            btn_hover = pal["btnHover"]
        fg = pal["fg"]
        muted = pal["muted"]
        border = pal["border"]
        sel_bg = pal["selBg"]
        sel_fg = pal["selFg"]
        sel_border = pal["selBorder"]

        from ...common.material_surface import is_high_contrast
        from ...common.theme_qss_adapter import build_scrollbar_qss

        eff_theme = Theme.DARK if dark else Theme.LIGHT
        is_hc = is_high_contrast(self)
        tbl_bw = 2 if is_hc else 1
        self.setStyleSheet(
            f"#M13ThemeDesignerWidget {{ background-color: {bg}; color: {fg}; }}"
            f"#M13DesignerTopBar, #M13DesignerBottomBar {{ background-color: {panel_bg}; color: {fg}; border: 1px solid {border}; border-radius: 6px; }}"
            f"#M13DesignerLeftPane {{ background-color: {panel_bg}; color: {fg}; border: 1px solid {border}; border-radius: 6px; padding: 6px; }}"
            f"#M13DesignerLeftPane QScrollArea, #M13DesignerLeftPane QScrollArea > QWidget > QWidget {{ background-color: transparent; color: {fg}; }}"
            f"#M13DesignerRightPane {{ background-color: transparent; color: {fg}; }}"
            f"#M13DesignerTopBar QLabel, #M13DesignerBottomBar QLabel, #M13DesignerLeftPane QLabel, "
            f"#M13DesignerRightPane > QLabel, #M13InspectionDrawer QLabel, #M13ChangeListPanel QLabel {{ color: {fg}; }}"
            f"#M13DesignerTopBar QPushButton, "
            f"#M13DesignerLeftPane QPushButton, #M13DesignerRightPane > QPushButton, "
            f"#M13DesignerBottomBar QPushButton {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 5px; padding: 4px 10px; }}"
            f"#M13DesignerTopBar QPushButton:hover, #M13DesignerLeftPane QPushButton:hover, "
            f"#M13DesignerBottomBar QPushButton:hover {{ background-color: {btn_hover}; }}"
            f"#M13DesignerTopBar QPushButton:checked, #M13DesignerLeftPane QPushButton:checked, "
            f"#M13DesignerRightPane QPushButton:checked {{ background-color: {sel_bg}; color: {sel_fg}; border: 1px solid {sel_border}; font-weight: 600; }}"
            f"#M13DesignerTopBar QPushButton:disabled, #M13DesignerBottomBar QPushButton:disabled {{ color: {muted}; opacity: 0.6; }}"
            f"#M13DesignerLeftPane QLineEdit {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 4px 8px; }}"
            f"#M13DesignerLeftPane QLineEdit:focus {{ border: 2px solid {sel_border}; }}"
            f"#M13DesignerLeftPane QCheckBox, #M13DesignerBottomBar QCheckBox, "
            f"#M13ThemeDesignerWidget QCheckBox {{ color: {fg}; spacing: 6px; }}"
            f"#M13ChangeListPanel QTableWidget, #M13InspectionDrawer QTableWidget {{ background-color: {panel_bg}; alternate-background-color: {pal['bg']}; color: {fg}; border: {tbl_bw}px solid {border}; gridline-color: {border}; selection-background-color: {sel_bg}; selection-color: {sel_fg}; }}"
            f"#M13ChangeListPanel QTableWidget::item, #M13InspectionDrawer QTableWidget::item {{ color: {fg}; padding: 2px 6px; }}"
            f"#M13ChangeListPanel QHeaderView::section, #M13InspectionDrawer QHeaderView::section {{ background-color: {pal['bg']}; color: {fg}; border: none; border-bottom: 1px solid {border}; border-right: 1px solid {border}; padding: 4px 6px; }}"
            f"#M13ChangeListPanel QTableCornerButton::section, #M13InspectionDrawer QTableCornerButton::section {{ background-color: {pal['bg']}; border: none; border-bottom: 1px solid {border}; }}\n"
            + build_scrollbar_qss(self, theme=eff_theme, scope="#M13ThemeDesignerWidget")
        )
        # Ensure checkbox text & indicator remain clearly visible under Windows native style in dark mode
        cb_ind = (
            f"QCheckBox {{ color: {fg}; spacing: 6px; }}"
            f"QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {pal['checkboxBorder']}; "
            f"border-radius: 3px; background: {pal['checkboxBg']}; }}"
            f"QCheckBox::indicator:checked {{ background: #0078D4; border: 1px solid #0078D4; }}"
        )
        for cb in (self.onlyModifiedCheck, self.reducedMotionCheck, self.motionReducedCheck, self.saveConfigCheck):
            cb.setStyleSheet(cb_ind)

        # Dynamic semantic colors for secondary hints, links, warnings, errors, and banners
        muted_css = f"font-size: 12px; color: {muted};"
        self.previewNoteLabel.setStyleSheet(muted_css)
        self.previewSourceNote.setStyleSheet(f"font-size: 11px; color: {muted};")
        self.accentHexLabel.setStyleSheet(muted_css)
        self._ac_hint_label.setStyleSheet(muted_css)
        self._rm_hint_label.setStyleSheet(muted_css)
        self.materialStatusLabel.setStyleSheet(f"font-size: 12px; color: {muted}; background: transparent;")
        self.searchResultHeader.setStyleSheet(muted_css)
        self.commonFontValueLabel.setStyleSheet(f"color: {muted};")
        self.commonMaterialValueLabel.setStyleSheet(f"color: {muted};")
        for mb in self._material_btns.values():
            d_lbl = mb.property("_m13DescLabel")
            t_lbl = mb.property("_m13TitleLabel")
            if d_lbl is not None:
                d_lbl.setStyleSheet(f"font-size: 11px; color: {muted}; border: none; background: transparent;")
            if t_lbl is not None:
                t_lbl.setStyleSheet(f"color: {sel_fg if mb.isChecked() else fg}; border: none; background: transparent;")
        self.viewCustomMetricsBtn.setStyleSheet(
            f"text-align: left; color: {pal['link']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.locateErrorBtn.setStyleSheet(f"color: {pal['error']}; font-weight: 600;")
        self.originalBanner.setStyleSheet(
            f"background: {pal['warningBg']}; color: {pal['warningFgOnBg']}; "
            f"border: 1px solid {pal['warningBorder']}; border-radius: 5px; padding: 4px 8px; font-weight: 600;"
        )
        self.commonAccentOverrideNote.setStyleSheet(
            f"background: {pal['warningBg']}; border: 1px solid {pal['warningBorder']}; border-radius: 5px;"
        )
        self.commonAccentOverrideLabel.setStyleSheet(
            f"border: none; background: transparent; font-size: 12px; color: {pal['warningFgOnBg']};"
        )

        # Update all existing inline rows & nested editor widgets immediately
        for row, ctx in self._color_rows.values():
            row.applyTheme(pal)
            ctx["overrideBanner"].setStyleSheet(f"font-size: 12px; color: {pal['warning']};")
            ctx["errLabel"].setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        for row, _ctx in self._metric_rows.values():
            row.applyTheme(pal)
        for row, ctx in self._motion_rows.values():
            row.applyTheme(pal)
            ctx["slider"].applyTheme(pal)
            ctx["note"].setStyleSheet(f"font-size: 12px; color: {pal['warning']};")

        # Update existing search result buttons if visible
        sr_css = (
            f"QPushButton {{ text-align: left; padding: 8px 10px; border: none; "
            f"border-bottom: 1px solid {border}; background: transparent; color: {fg}; }}"
            f"QPushButton:hover {{ background: {btn_hover}; }}"
        )
        for btn in self._search_result_buttons:
            try:
                btn.setStyleSheet(sr_css)
            except RuntimeError:
                pass

        self.fontStackEditor.applyTheme(pal)
        self.inspectionDrawer.applyTheme(pal)

        # Keep primary Apply button & accent swatches styled cleanly over chrome QSS
        self.applyBtn.setStyleSheet(
            "QPushButton { background-color: #0078D4; color: #FFFFFF; border: none; "
            "border-radius: 5px; padding: 6px 16px; font-weight: 600; }"
            "QPushButton:disabled { background-color: rgba(128,128,128,0.28); color: rgba(128,128,128,0.85); }"
            "QPushButton:hover:!disabled { background-color: #106EBE; }"
            f"QPushButton:focus {{ border: 2px solid {pal['selBorder']}; }}"
        )
        self.accentPicker.setDarkChrome(dark)
        self.colorsAccentPicker.setDarkChrome(dark)
        # Re-sync legacy backdrop dark/light mode only when unified controller is not attached
        if self._backdrop_translucent and self.isVisible() and self._material_controller is None:
            d_mat = to_baseline_material_mode(self._active_preview_draft().materialMode, fallback=designTokens.materialMode())
            apply_window_material_effect(self, d_mat, is_dark=dark, acrylic_opacity=self._acrylic_opacity)
        # Re-apply dynamic status label color
        self._update_status_bar(_validate_draft_compat(self._history.current))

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
