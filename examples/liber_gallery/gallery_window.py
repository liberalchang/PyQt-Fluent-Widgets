# coding:utf-8
"""Unified desktop Gallery window for PySide6-Fluent-Widgets-Liber (G3/G4)."""

from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QHBoxLayout,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    ComboBox,
    DensityMode,
    DragOnlySplitter,
    EmptyState,
    FluentIcon,
    PlainTextEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SemanticColor,
    StatusBar,
    SwitchButton,
    Tag,
    TagVariant,
    Theme,
    TransparentPushButton,
    colorToQss,
    density,
    designMetric,
    designTokens,
    isDarkThemeMode,
    isReducedMotion,
    qconfig,
    semanticColor,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.font import getFont

from ._sidebar_widgets import KIND_LABELS, ORIGIN_LABELS
from .gallery_navigation import BY_ID, ITEMS, TYPES
from .gallery_selection import select_state
from .gallery_sidebar import GallerySidebar
from .official_loader import official_logo_icon
from .previews import create_preview_widget


ACCENT_PRESETS = [
    ("#009faa", "默认青绿"),
    ("#0078d4", "Fluent 蓝"),
    ("#d83b01", "活力橙"),
    ("#107c10", "森林绿"),
    ("#744da9", "优雅紫"),
]

_HEAVY_CATEGORIES = frozenset({"drawing"})
_HEAVY_ENTRY_IDS = frozenset({
    "echarts-chart",
    "chat-streaming-web",
    "hybrid-window",
    "official-media",
    "vispy-2d-3d-drawing",
    "scene-viewer-page",
    "scene-property-panel",
    "scene-overlays-measure",
})
_HEAVY_DEP_KEYWORDS = ("vispy", "webengine", "qtquick", "qtqml", "qtmultimedia")

_NARROW_API_BREAKPOINT = 940
_NARROW_NAV_BREAKPOINT = 720


def _is_heavy_item(item: Dict[str, Any]) -> bool:
    """Return True for items that should never remain alive while inactive."""
    iid = str(item.get("itemId", ""))
    eid = str(item.get("entryId", item.get("id", "")))
    if iid in _HEAVY_ENTRY_IDS or eid in _HEAVY_ENTRY_IDS:
        return True
    if str(item.get("categoryId", "")) in _HEAVY_CATEGORIES:
        return True
    if str(item.get("typeId", "")) in _HEAVY_CATEGORIES:
        return True
    dep = str(item.get("extraDep", "")).lower()
    if any(kw in dep for kw in _HEAVY_DEP_KEYWORDS):
        return True
    return False


def _create_item_preview(item: Dict[str, Any], parent: QWidget) -> QWidget:
    """Instantiate either a split sub-target widget or the legacy entry factory."""
    target_key = str(item.get("targetKey", "") or "")
    if target_key:
        origin = str(item.get("origin", "custom"))
        if origin == "official":
            from .official_targets import create_target
        else:
            from .custom_targets import create_target
        return create_target(item, parent)
    return create_preview_widget(str(item["previewFactory"]), parent)


def _dispose_preview_widget(widget: QWidget) -> None:
    """Call cleanup/shutdown once if present, detach, and schedule deletion."""
    cleanup = getattr(widget, "cleanup", None)
    if callable(cleanup):
        try:
            cleanup()
        except Exception:
            pass
    else:
        shutdown = getattr(widget, "shutdown", None)
        if callable(shutdown):
            try:
                shutdown()
            except Exception:
                pass
    try:
        widget.setParent(None)
        widget.deleteLater()
    except RuntimeError:
        pass


def _capture_lightweight_state(widget: QWidget) -> Optional[Dict[str, Any]]:
    """Capture serializable lightweight UI state without retaining widget references."""
    if widget is None:
        return None
    exporter = getattr(widget, "exportState", None) or getattr(widget, "saveGalleryState", None)
    if callable(exporter):
        try:
            data = exporter()
            if isinstance(data, dict):
                return {"_kind": "custom", "data": data}
        except Exception:
            pass

    # Duck-typed state capture for FileManagerPage without modifying pages/
    if (
        hasattr(widget, "_current_page")
        and hasattr(widget, "_checked_ids")
        and hasattr(widget, "_search_text")
        and hasattr(widget, "_type_filter")
        and hasattr(widget, "grid")
        and callable(getattr(widget, "refresh", None))
    ):
        grid = getattr(widget, "grid", None)
        scroll_v = 0
        if grid is not None and hasattr(grid, "verticalScrollBar"):
            try:
                scroll_v = int(grid.verticalScrollBar().value())
            except Exception:
                scroll_v = 0
        return {
            "_kind": "file_manager",
            "search_text": str(getattr(widget, "_search_text", "")),
            "type_filter": str(getattr(widget, "_type_filter", "ALL")),
            "current_page": int(getattr(widget, "_current_page", 1)),
            "checked_ids": set(getattr(widget, "_checked_ids", ())),
            "sort_key": str(getattr(widget, "_sort_key", "")),
            "sort_order": getattr(widget, "_sort_order", None),
            "scroll_v": scroll_v,
            "row_height_idx": (
                widget.rowHeightCombo.currentIndex()
                if hasattr(widget, "rowHeightCombo")
                else None
            ),
            "state_idx": (
                widget.stateCombo.currentIndex()
                if hasattr(widget, "stateCombo")
                else None
            ),
        }

    # Generic scroll/selection state for FluentDataGrid previews
    grids = []
    if hasattr(widget, "checkedIds") and hasattr(widget, "verticalScrollBar"):
        grids.append(widget)
    else:
        for child in widget.findChildren(QWidget):
            if hasattr(child, "checkedIds") and hasattr(child, "setCheckedIds") and hasattr(child, "verticalScrollBar"):
                grids.append(child)
                break
    if grids:
        g = grids[0]
        try:
            checked = list(g.checkedIds())
            scroll_v = int(g.verticalScrollBar().value())
            return {
                "_kind": "data_grid",
                "checked_ids": checked,
                "scroll_v": scroll_v,
            }
        except Exception:
            pass
    return None


def _restore_lightweight_state(widget: QWidget, state: Optional[Dict[str, Any]]) -> bool:
    """Restore lightweight state captured by _capture_lightweight_state()."""
    if widget is None or not state:
        return False
    kind = state.get("_kind")
    if kind == "custom":
        importer = getattr(widget, "importState", None) or getattr(widget, "restoreGalleryState", None)
        if callable(importer):
            try:
                importer(state.get("data", {}))
                return True
            except Exception:
                return False
        return False

    if kind == "file_manager":
        try:
            widget._search_text = str(state.get("search_text", ""))
            if hasattr(widget, "searchEdit") and widget.searchEdit.text() != widget._search_text:
                widget.searchEdit.blockSignals(True)
                widget.searchEdit.setText(widget._search_text)
                widget.searchEdit.blockSignals(False)

            type_filter = str(state.get("type_filter", "ALL"))
            widget._type_filter = type_filter
            if hasattr(widget, "typeFilterCombo"):
                combo = widget.typeFilterCombo
                for i in range(combo.count()):
                    if str(combo.itemData(i)) == type_filter:
                        combo.blockSignals(True)
                        combo.setCurrentIndex(i)
                        combo.blockSignals(False)
                        break

            widget._sort_key = str(state.get("sort_key", ""))
            widget._sort_order = state.get("sort_order", None)
            widget._checked_ids = set(state.get("checked_ids", ()))
            widget._current_page = max(1, int(state.get("current_page", 1)))

            if hasattr(widget, "rowHeightCombo") and state.get("row_height_idx") is not None:
                idx = int(state["row_height_idx"])
                if 0 <= idx < widget.rowHeightCombo.count():
                    widget.rowHeightCombo.setCurrentIndex(idx)
            if hasattr(widget, "stateCombo") and state.get("state_idx") is not None:
                idx = int(state["state_idx"])
                if 0 <= idx < widget.stateCombo.count():
                    widget.stateCombo.setCurrentIndex(idx)

            widget.refresh()
            grid = getattr(widget, "grid", None)
            if grid is not None and hasattr(grid, "verticalScrollBar"):
                grid.verticalScrollBar().setValue(int(state.get("scroll_v", 0)))
            return True
        except Exception:
            return False

    if kind == "data_grid":
        target = widget if hasattr(widget, "setCheckedIds") else None
        if target is None:
            for child in widget.findChildren(QWidget):
                if hasattr(child, "setCheckedIds") and hasattr(child, "verticalScrollBar"):
                    target = child
                    break
        if target is None:
            return False
        try:
            target.setCheckedIds(list(state.get("checked_ids", ())))
            target.verticalScrollBar().setValue(int(state.get("scroll_v", 0)))
            return True
        except Exception:
            return False

    return False


class LiberGalleryWindow(QWidget):
    """Desktop Gallery organized by 13 functional categories with source tags."""

    entrySelected = Signal(str)
    itemSelected = Signal(str)
    codeCopied = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        initialEntryId: str = "file-manager-page",
        cacheMode: str = "lru",
        maxCachedPages: int = 2,
        controllerFactory: Optional[Callable[[QWidget], Any]] = None,
        surfaceResolver: Optional[Callable[..., Any]] = None,
        effectsChecker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("LiberGalleryWindow")
        self.setWindowTitle("PySide6-Fluent-Widgets-Liber · Liber Gallery")
        logo_icon = official_logo_icon()
        if not logo_icon.isNull():
            self.setWindowIcon(logo_icon)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("fluentSurfaceRole", "base")
        self.resize(1280, 820)

        self._controller_factory = controllerFactory
        self._surface_resolver = surfaceResolver
        self._effects_checker = effectsChecker
        self._material_controller: Any = None
        self._material_snapshot: Any = None
        self._backdrop_active: bool = False

        if cacheMode not in ("none", "state", "lru"):
            raise ValueError(f"Unsupported cacheMode: {cacheMode!r}")
        self._cache_mode: str = cacheMode
        self._max_cached_pages: int = max(0, int(maxCachedPages))
        self._preview_cache: "OrderedDict[str, Tuple[QWidget, Tuple]]" = OrderedDict()
        self._cache_epoch: int = 0
        self._saved_states: Dict[str, Dict[str, Any]] = {}
        self._entry_generation: int = 0
        self._selection_version: int = 0
        self._lifecycle_stats: Dict[str, int] = {
            "created": 0,
            "reused": 0,
            "destroyed": 0,
            "heavy_destroyed": 0,
            "evicted": 0,
            "state_saved": 0,
            "state_restored": 0,
        }

        self._type_label_map: Dict[str, str] = {"ALL": "全部类别"}
        for t in TYPES:
            self._type_label_map[str(t["id"])] = str(t.get("label", t["id"]))
        self._total_demo_pages: int = len({str(it.get("entryId", "")) for it in ITEMS})
        self._origin_item_counts: Dict[str, int] = {
            "official": sum(1 for it in ITEMS if str(it.get("origin")) == "official"),
            "enhanced": sum(1 for it in ITEMS if str(it.get("origin")) == "enhanced"),
            "custom": sum(1 for it in ITEMS if str(it.get("origin")) == "custom"),
        }

        self._active_type_id: str = "ALL"
        self._active_origin: str = "ALL"
        self._search_text: str = ""
        self._active_item_id: str = ""
        self._active_entry_id: str = ""
        self._visible_item_ids: List[str] = []
        self._last_counts: Dict[str, int] = {}
        self._recent_by_type: Dict[str, str] = {}
        self._current_preview: Optional[QWidget] = None
        self._cleaned = False

        # Responsive narrow-window state
        self._api_auto_hidden = False
        self._api_user_override: Optional[bool] = None
        self._nav_drawer_open = False
        self._in_narrow_nav_mode = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Top parameter bar (horizontally scrollable on very narrow / high-DPI windows) ----
        self.paramBar = ScrollArea(self)
        self.paramBar.setObjectName("GalleryParamBar")
        self.paramBar.setWidgetResizable(True)
        self.paramBar.setFrameShape(ScrollArea.NoFrame)
        self.paramBar.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.paramBar.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.paramBar.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.paramBar.setAttribute(Qt.WA_StyledBackground, True)

        self._paramInner = QWidget(self.paramBar)
        self._paramInner.setObjectName("GalleryParamBarInner")
        self._paramInner.setAttribute(Qt.WA_StyledBackground, True)
        pb = QHBoxLayout(self._paramInner)
        pb.setContentsMargins(16, 8, 16, 8)
        pb.setSpacing(10)

        self.brandLabel = BodyLabel("Liber Gallery", self._paramInner)
        self.brandLabel.setObjectName("GalleryBrandLabel")
        pb.addWidget(self.brandLabel)
        self.brandSubtitle = CaptionLabel("控件与演示导航", self._paramInner)
        self.brandSubtitle.setObjectName("GalleryBrandSubtitle")
        pb.addWidget(self.brandSubtitle)
        pb.addStretch(1)

        self.themeParamLabel = CaptionLabel("主题", self._paramInner)
        pb.addWidget(self.themeParamLabel)
        self.themeCombo = ComboBox(self._paramInner)
        self.themeCombo.addItem("浅色", userData=Theme.LIGHT)
        self.themeCombo.addItem("深色", userData=Theme.DARK)
        self.themeCombo.setCurrentIndex(1 if isDarkThemeMode() else 0)
        self.themeCombo.setAccessibleName("切换主题")
        self.themeCombo.setToolTip("主题")
        self.themeCombo.currentIndexChanged.connect(self._on_theme_changed)
        pb.addWidget(self.themeCombo)

        self.accentParamLabel = CaptionLabel("强调色", self._paramInner)
        pb.addWidget(self.accentParamLabel)
        self.accentCombo = ComboBox(self._paramInner)
        for hex_val, name in ACCENT_PRESETS:
            self.accentCombo.addItem(name, userData=hex_val)
        self.accentCombo.setAccessibleName("选择强调色")
        self.accentCombo.setToolTip("强调色")
        self.accentCombo.currentIndexChanged.connect(self._on_accent_changed)
        pb.addWidget(self.accentCombo)

        self.densityParamLabel = CaptionLabel("密度", self._paramInner)
        pb.addWidget(self.densityParamLabel)
        self.densityCombo = ComboBox(self._paramInner)
        for mode, label in (
            (DensityMode.COMPACT, "紧凑"),
            (DensityMode.STANDARD, "标准"),
            (DensityMode.COMFORTABLE, "宽松"),
        ):
            self.densityCombo.addItem(label, userData=mode)
        self._sync_density_combo()
        self.densityCombo.setAccessibleName("切换密度")
        self.densityCombo.setToolTip("界面密度")
        self.densityCombo.currentIndexChanged.connect(self._on_density_changed)
        pb.addWidget(self.densityCombo)

        self.reducedMotionLabel = CaptionLabel("减少动效", self._paramInner)
        pb.addWidget(self.reducedMotionLabel)
        self.reducedMotionSwitch = SwitchButton(self._paramInner)
        self.reducedMotionSwitch.setChecked(isReducedMotion())
        self.reducedMotionSwitch.setAccessibleName("减少动效")
        self.reducedMotionSwitch.setToolTip("减少动效")
        self.reducedMotionSwitch.checkedChanged.connect(self._on_reduced_motion_changed)
        pb.addWidget(self.reducedMotionSwitch)

        self.windowMaterialBtn = PushButton("窗口与材质", self._paramInner, FluentIcon.TRANSPARENT)
        self.windowMaterialBtn.setAccessibleName("打开窗口与材质验收页")
        self.windowMaterialBtn.setToolTip("打开窗口与材质验收页（请求切换、后端回读诊断、FluentWindow 与普通 QWidget 对照）")
        self.windowMaterialBtn.clicked.connect(self.openWindowMaterialPage)
        pb.addWidget(self.windowMaterialBtn)

        self.themeDesignerBtn = PushButton("主题设计器", self._paramInner, FluentIcon.PALETTE)
        self.themeDesignerBtn.setAccessibleName("打开主题设计器")
        self.themeDesignerBtn.setToolTip("打开 M13 主题设计器（隔离预览、草稿导入导出、撤销与回滚）")
        self.themeDesignerBtn.clicked.connect(self.openThemeDesigner)
        pb.addWidget(self.themeDesignerBtn)
        self._theme_designer_dialog = None
        self.paramBar.setWidget(self._paramInner)
        self.paramBar.setFixedHeight(max(48, self._paramInner.sizeHint().height()))
        root.addWidget(self.paramBar)

        # ---- Main splitter: left sidebar | right workspace ----
        self.splitter = DragOnlySplitter(Qt.Horizontal, self)
        self.splitter.setObjectName("GalleryMainSplitter")
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(4)

        self.sidebar = GallerySidebar(
            TYPES,
            total_items=len(ITEMS),
            origin_item_counts=self._origin_item_counts,
            parent=self.splitter,
        )
        self.sidebar.setMinimumWidth(248)
        self.sidebar.setMaximumWidth(380)
        self.sidebar.searchSubmitted.connect(self._on_sidebar_search_submitted)
        self.sidebar.originSelected.connect(self.setOriginFilter)
        self.sidebar.categorySelected.connect(self.setCategory)
        self.sidebar.itemChosen.connect(self._on_sidebar_item_chosen)
        self.sidebar.itemReturnPressed.connect(self._on_sidebar_item_return_pressed)
        self.sidebar.resetRequested.connect(self.resetFilters)

        # Convenience aliases preserving compatibility with M9/M11/M17 tests
        self.searchEdit = self.sidebar.searchEdit
        self.originCombo = self.sidebar.originCombo
        self.entryList = self.sidebar.entryList

        # ---- Right workspace ----
        right = QWidget(self.splitter)
        right.setObjectName("GalleryWorkspace")
        right.setAttribute(Qt.WA_StyledBackground, True)
        right.setMinimumWidth(260)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(18, 12, 18, 12)
        rl.setSpacing(8)

        # Breadcrumb + narrow-mode toggles
        bc_row = QHBoxLayout()
        bc_row.setContentsMargins(0, 0, 0, 0)
        bc_row.setSpacing(6)

        self.navToggleBtn = PushButton("导航", right, FluentIcon.MENU)
        self.navToggleBtn.setAccessibleName("展开或收起导航侧栏")
        self.navToggleBtn.clicked.connect(self._toggle_narrow_nav)
        self.navToggleBtn.hide()
        bc_row.addWidget(self.navToggleBtn)

        self.breadcrumbCategoryBtn = TransparentPushButton("", right)
        self.breadcrumbCategoryBtn.setObjectName("GalleryBreadcrumbCat")
        self.breadcrumbCategoryBtn.setCursor(Qt.PointingHandCursor)
        self.breadcrumbCategoryBtn.setFlat(True)
        self.breadcrumbCategoryBtn.setAccessibleName("跳转到当前功能类别")
        self.breadcrumbCategoryBtn.clicked.connect(self._on_breadcrumb_category_clicked)
        bc_row.addWidget(self.breadcrumbCategoryBtn)

        self.breadcrumbSepLabel = CaptionLabel("/", right)
        self.breadcrumbSepLabel.setObjectName("GalleryBreadcrumbSep")
        bc_row.addWidget(self.breadcrumbSepLabel)

        self.breadcrumbItemLabel = CaptionLabel("", right)
        self.breadcrumbItemLabel.setObjectName("GalleryBreadcrumbItem")
        bc_row.addWidget(self.breadcrumbItemLabel)

        self.parentOriginLabel = CaptionLabel("", right)
        self.parentOriginLabel.setObjectName("GalleryParentHint")
        self.parentOriginLabel.hide()
        bc_row.addWidget(self.parentOriginLabel)

        bc_row.addStretch(1)

        self.apiToggleBtn = TransparentPushButton("收起代码区", right)
        self.apiToggleBtn.setObjectName("GalleryApiToggleBtn")
        self.apiToggleBtn.setAccessibleName("收起或展开示例代码与 API 区域")
        self.apiToggleBtn.clicked.connect(self._toggle_api_pane)
        self.apiToggleBtn.setFixedHeight(26)
        bc_row.addWidget(self.apiToggleBtn)
        rl.addLayout(bc_row)

        # Control title row
        eh = QHBoxLayout()
        eh.setSpacing(8)
        self.entryTitleLabel = BodyLabel("", right)
        self.entryTitleLabel.setObjectName("GalleryEntryTitle")
        self.entryTitleLabel.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        self.categoryTag = Tag("", variant=TagVariant.INFO, parent=right)
        self.originTag = Tag("", variant=TagVariant.NEUTRAL, parent=right)
        self.kindTag = Tag("", variant=TagVariant.NEUTRAL, parent=right)
        self.kindTag.hide()
        self.depTag = Tag("", variant=TagVariant.WARNING, parent=right)
        self.depTag.hide()
        eh.addWidget(self.entryTitleLabel)
        eh.addWidget(self.categoryTag)
        eh.addWidget(self.originTag)
        eh.addWidget(self.kindTag)
        eh.addWidget(self.depTag)
        eh.addStretch(1)
        self.copyCodeBtn = PrimaryPushButton("复制代码", right, FluentIcon.COPY)
        self.copyCodeBtn.setAccessibleName("复制当前示例代码")
        self.copyCodeBtn.clicked.connect(self.copyCurrentCode)
        eh.addWidget(self.copyCodeBtn)
        rl.addLayout(eh)

        self.entrySummaryLabel = CaptionLabel("", right)
        self.entrySummaryLabel.setObjectName("GalleryEntrySummary")
        self.entrySummaryLabel.setWordWrap(True)
        rl.addWidget(self.entrySummaryLabel)

        # Vertical splitter: live preview stage | code / API / properties
        self.rightSplitter = DragOnlySplitter(Qt.Vertical, right)
        self.rightSplitter.setObjectName("GalleryRightSplitter")
        self.rightSplitter.setChildrenCollapsible(False)
        self.rightSplitter.setHandleWidth(5)

        self.previewStack = QStackedWidget(self.rightSplitter)
        self.previewStack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.emptySearchState = EmptyState(
            title="当前筛选无结果",
            description="请调整搜索关键词、来源或功能类别。",
            icon=FluentIcon.SEARCH,
            parent=self.previewStack,
        )
        self.emptySearchState.setPrimaryAction("重置筛选", self.resetFilters)

        self.previewHolder = QWidget(self.previewStack)
        self.previewHolder.setObjectName("GalleryPreviewStage")
        self.previewHolder.setAttribute(Qt.WA_StyledBackground, True)
        self.previewHolder.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self._previewHolderLayout = QVBoxLayout(self.previewHolder)
        self._previewHolderLayout.setContentsMargins(0, 0, 0, 0)
        self._previewHolderLayout.setSizeConstraint(QLayout.SetNoConstraint)
        self.previewStack.addWidget(self.emptySearchState)
        self.previewStack.addWidget(self.previewHolder)
        self.rightSplitter.addWidget(self.previewStack)

        self.detailTabs = QTabWidget(self.rightSplitter)
        self.detailTabs.setObjectName("GalleryDetailTabs")
        self.detailTabs.setAccessibleName("示例代码与 API 说明")

        self.codeView = PlainTextEdit(self.detailTabs)
        self.codeView.setObjectName("GalleryCodeView")
        self.codeView.setReadOnly(True)
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(10)
        self.codeView.setFont(mono)
        self.detailTabs.addTab(self.codeView, "示例代码")

        self.metaView = PlainTextEdit(self.detailTabs)
        self.metaView.setObjectName("GalleryMetaView")
        self.metaView.setReadOnly(True)
        self.detailTabs.addTab(self.metaView, "API 与说明")

        self._init_property_tab()

        self.rightSplitter.addWidget(self.detailTabs)
        self.rightSplitter.setStretchFactor(0, 3)
        self.rightSplitter.setStretchFactor(1, 1)
        self.rightSplitter.setSizes([500, 190])
        rl.addWidget(self.rightSplitter, 1)

        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([304, 976])
        root.addWidget(self.splitter, 1)

        self.statusBar = StatusBar(self)
        root.addWidget(self.statusBar)

        # Keyboard shortcuts: Ctrl+K focuses search; Esc clears search / closes narrow drawer
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._search_shortcut.activated.connect(self._focus_search)
        self._esc_shortcut = QShortcut(QKeySequence("Escape"), self)
        self._esc_shortcut.activated.connect(self._handle_escape)

        # Tab order across main regions
        self.setTabOrder(self.entryList, self.copyCodeBtn)
        self.setTabOrder(self.copyCodeBtn, self.detailTabs)

        designTokens.subscribe(self, self._apply_style)
        qconfig.themeChanged.connect(self._sync_param_controls)
        qconfig.themeColorChanged.connect(self._sync_param_controls)
        self._attach_material_controller()
        self._apply_style()

        # Resolve initial selection (accepts either itemId or parent entryId)
        initial_preferred = self._resolve_initial_item_id(initialEntryId)
        self._commit_state(
            preferred_id=initial_preferred,
            sync_search_text=True,
            record_item_type=bool(initial_preferred),
        )

    # ------------------------------------------------------------------
    # Initial & compatibility resolution
    # ------------------------------------------------------------------
    @staticmethod
    def _resolve_initial_item_id(initial_id: str) -> str:
        target = str(initial_id or "").strip()
        if not target:
            return ""
        if target in BY_ID:
            return target
        for item in ITEMS:
            if str(item.get("entryId", "")) == target:
                return str(item["itemId"])
        return ""

    def _focus_search(self) -> None:
        if self._in_narrow_nav_mode and not self.sidebar.isVisible():
            self._nav_drawer_open = True
            self.sidebar.show()
        self.searchEdit.setFocus()
        self.searchEdit.selectAll()

    def _handle_escape(self) -> None:
        focus = QApplication.focusWidget()
        if focus is not None and focus is not self.searchEdit and not self.searchEdit.isAncestorOf(focus):
            if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
                return
        if self._search_text.strip() or self.searchEdit.text().strip():
            self.setSearchText("")
            return
        if self._in_narrow_nav_mode and self.sidebar.isVisible():
            self._nav_drawer_open = False
            self.sidebar.hide()

    def _on_breadcrumb_category_clicked(self) -> None:
        item = BY_ID.get(self._active_item_id)
        if item is not None:
            tid = str(item.get("typeId", "ALL"))
            self.setCategory(tid)

    # ------------------------------------------------------------------
    # Narrow window responsive behavior
    # ------------------------------------------------------------------
    def _toggle_api_pane(self) -> None:
        vis = self.detailTabs.isVisible()
        self._api_user_override = not vis
        self.detailTabs.setVisible(not vis)
        self._sync_api_toggle_btn()

    def _sync_api_toggle_btn(self) -> None:
        if self.detailTabs.isVisible():
            self.apiToggleBtn.setText("收起代码区")
        else:
            self.apiToggleBtn.setText("展开代码区")

    def _toggle_narrow_nav(self) -> None:
        self._nav_drawer_open = not self.sidebar.isVisible()
        self.sidebar.setVisible(self._nav_drawer_open)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        w = self.width()

        # Collapse API/code pane first on medium-narrow widths
        if w < _NARROW_API_BREAKPOINT:
            if self._api_user_override is None and not self._api_auto_hidden:
                self._api_auto_hidden = True
                self.detailTabs.hide()
                self._sync_api_toggle_btn()
        else:
            if self._api_auto_hidden and self._api_user_override is None:
                self._api_auto_hidden = False
                self.detailTabs.show()
                self._sync_api_toggle_btn()

        # Hide sidebar behind toggle button on very narrow widths
        if w < _NARROW_NAV_BREAKPOINT:
            if not self._in_narrow_nav_mode:
                self._in_narrow_nav_mode = True
                self.navToggleBtn.show()
                self.brandSubtitle.hide()
                if not self._nav_drawer_open:
                    self.sidebar.hide()
        else:
            if self._in_narrow_nav_mode:
                self._in_narrow_nav_mode = False
                self._nav_drawer_open = False
                self.navToggleBtn.hide()
                self.brandSubtitle.show()
                self.sidebar.show()

        # Tighten parameter bar labels on narrow widths to prevent horizontal crowding
        compact_bar = w < 1020
        self.brandSubtitle.setVisible(not compact_bar and not self._in_narrow_nav_mode)
        show_param_labels = w >= 960
        for lbl in (self.themeParamLabel, self.accentParamLabel, self.densityParamLabel, self.reducedMotionLabel):
            lbl.setVisible(show_param_labels)

    # ------------------------------------------------------------------
    # Public navigation & compatibility API
    # ------------------------------------------------------------------
    def categories(self) -> List[Dict[str, str]]:
        """Return the 13 functional category descriptors (excluding virtual 'ALL')."""
        return list(TYPES)

    def visibleItemIds(self) -> List[str]:
        return list(self._visible_item_ids)

    def activeItemId(self) -> str:
        return self._active_item_id

    def visibleEntryIds(self) -> List[str]:
        """Return deduplicated parent entryIds of currently visible items, preserving order."""
        seen = set()
        result: List[str] = []
        for iid in self._visible_item_ids:
            it = BY_ID.get(iid)
            if it is None:
                continue
            eid = str(it.get("entryId", ""))
            if eid and eid not in seen:
                seen.add(eid)
                result.append(eid)
        return result

    def activeEntryId(self) -> str:
        return self._active_entry_id

    def currentPreview(self) -> Optional[QWidget]:
        return self._current_preview

    def entryGeneration(self) -> int:
        return self._entry_generation

    def cacheMode(self) -> str:
        return self._cache_mode

    def maxCachedPages(self) -> int:
        return self._max_cached_pages

    def setCacheMode(self, mode: str, *, maxCachedPages: Optional[int] = None) -> None:
        if mode not in ("none", "state", "lru"):
            raise ValueError(f"Unsupported cacheMode: {mode!r}")
        self._cache_mode = mode
        if maxCachedPages is not None:
            self._max_cached_pages = max(0, int(maxCachedPages))
        if mode != "lru":
            self._evict_all_cached_instances()
        else:
            self._trim_preview_cache()
        if mode == "none":
            self._saved_states.clear()

    def lifecycleStats(self) -> Dict[str, Any]:
        return {
            **self._lifecycle_stats,
            "cache_mode": self._cache_mode,
            "max_cached_pages": self._max_cached_pages,
            "cached_entry_ids": list(self._preview_cache.keys()),
            "saved_state_ids": list(self._saved_states.keys()),
            "entry_generation": self._entry_generation,
        }

    def clearPreviewCache(self, *, clearStates: bool = True) -> None:
        """Dispose all inactive cached previews and optionally clear saved lightweight states."""
        self._evict_all_cached_instances()
        if clearStates:
            self._saved_states.clear()

    def _consume_pending_search(self) -> Optional[str]:
        """Fold uncommitted debounced search text into the active query before other state changes."""
        pending = self.sidebar.takePendingSearchText()
        if pending is not None:
            self._search_text = str(pending or "")
        return pending

    def setOriginFilter(self, origin: str) -> None:
        target = str(origin or "ALL")
        if target not in ("ALL", "official", "enhanced", "custom"):
            target = "ALL"
        pending = self._consume_pending_search()
        if target == self._active_origin and pending is None:
            return
        self._active_origin = target
        self._commit_state(preferred_id="", sync_search_text=False)

    def setCategory(self, category_id: str) -> None:
        cid = str(category_id or "ALL")
        if cid != "official" and cid != "ALL" and cid not in self._type_label_map:
            return
        pending = self._consume_pending_search()
        # Legacy compatibility: setCategory("official") -> "ALL" category + "official" origin
        if cid == "official":
            self._active_type_id = "ALL"
            self._active_origin = "official"
            self._commit_state(preferred_id="", sync_search_text=False)
            return
        if cid == self._active_type_id and pending is None:
            return
        self._active_type_id = cid
        self._commit_state(preferred_id="", sync_search_text=False)

    def setSearchText(self, text: str) -> None:
        self.sidebar.cancelPendingSearch()
        val = str(text or "")
        if val == self._search_text and self.searchEdit.text() == val:
            return
        self._search_text = val
        self._commit_state(preferred_id="", sync_search_text=True)

    def resetFilters(self) -> None:
        self.sidebar.cancelPendingSearch()
        self._active_type_id = "ALL"
        self._active_origin = "ALL"
        self._search_text = ""
        self._commit_state(preferred_id="", sync_search_text=True)
        self.statusBar.showMessage("已重置全部筛选条件", 1800)

    def searchAllCategories(self) -> None:
        """Expand scope to all functional categories while keeping origin and query."""
        self._consume_pending_search()
        self._active_type_id = "ALL"
        self._commit_state(preferred_id="", sync_search_text=False)

    def searchAllOrigins(self) -> None:
        """Expand scope to all sources while keeping category and query."""
        self._consume_pending_search()
        self._active_origin = "ALL"
        self._commit_state(preferred_id="", sync_search_text=False)

    def selectItem(self, item_id: str) -> bool:
        """Select a currently visible item by itemId. Never mutates active filters."""
        iid = str(item_id or "")
        if not iid or iid not in BY_ID:
            return False
        pending = self._consume_pending_search()
        if pending is None and iid not in self._visible_item_ids:
            return False
        self._commit_state(preferred_id=iid, sync_search_text=False, record_item_type=True)
        return self._active_item_id == iid

    def selectEntry(self, entry_id: str) -> bool:
        """Locate a parent demo by entryId using the first visible item in ITEMS order."""
        eid = str(entry_id or "")
        if not eid:
            return False
        visible_set = set(self._visible_item_ids)
        for item in ITEMS:
            if str(item.get("entryId", "")) == eid and str(item["itemId"]) in visible_set:
                return self.selectItem(str(item["itemId"]))
        return False

    # ------------------------------------------------------------------
    # Sidebar intent handlers
    # ------------------------------------------------------------------
    def _on_sidebar_search_submitted(self, text: str) -> None:
        val = str(text or "")
        if val == self._search_text:
            return
        self._search_text = val
        self._commit_state(preferred_id="", sync_search_text=False)

    def _on_sidebar_item_chosen(self, item_id: str) -> None:
        if not item_id or item_id not in BY_ID:
            return
        pending = self._consume_pending_search()
        if pending is None:
            if item_id not in self._visible_item_ids:
                return
            if item_id == self._active_item_id and self._current_preview is not None:
                return
        self._commit_state(preferred_id=item_id, sync_search_text=False, record_item_type=True)

    def _on_sidebar_item_return_pressed(self, item_id: str) -> None:
        pending = self._consume_pending_search()
        if not item_id or item_id not in BY_ID:
            return
        if pending is not None or item_id in self._visible_item_ids:
            if pending is not None or item_id != self._active_item_id:
                self._commit_state(preferred_id=item_id, sync_search_text=False, record_item_type=True)
            if self._current_preview is not None:
                self._current_preview.setFocus(Qt.TabFocusReason)

    # ------------------------------------------------------------------
    # Single-pass state commit & preview lifecycle
    # ------------------------------------------------------------------
    def _commit_state(
        self,
        *,
        preferred_id: str = "",
        sync_search_text: bool = False,
        record_item_type: bool = False,
    ) -> None:
        if self._cleaned:
            return
        self._selection_version += 1
        version = self._selection_version

        state = select_state(
            type_id=self._active_type_id,
            origin=self._active_origin,
            query=self._search_text,
            current_id=self._active_item_id,
            recent=self._recent_by_type,
            preferred_id=preferred_id,
        )
        if version != self._selection_version:
            return

        visible = list(state.get("visible", ()))
        counts = dict(state.get("counts", {}))
        selected = str(state.get("selected", "") or "")

        self._visible_item_ids = visible
        self._last_counts = counts

        if selected and selected in BY_ID:
            self._recent_by_type[self._active_type_id] = selected
            if record_item_type:
                self._recent_by_type[str(BY_ID[selected].get("typeId", "ALL"))] = selected

        self.sidebar.applyState(
            type_id=self._active_type_id,
            origin=self._active_origin,
            query=self._search_text,
            counts=counts,
            visible_ids=visible,
            selected_id=selected,
            by_id=BY_ID,
            sync_search_text=sync_search_text,
        )
        if version != self._selection_version:
            return

        if selected:
            self._load_item(selected)
        else:
            self._show_empty_state(counts)

        if version != self._selection_version:
            return
        self._update_persistent_status()

    def _update_persistent_status(self) -> None:
        type_label = self._type_label_map.get(self._active_type_id, self._active_type_id)
        origin_label = "全部" if self._active_origin == "ALL" else ORIGIN_LABELS.get(self._active_origin, self._active_origin)
        vis_items = len(self._visible_item_ids)
        active_item = BY_ID.get(self._active_item_id)
        sel_text = str(active_item.get("displayName", self._active_item_id)) if active_item else "无"
        self.statusBar.setPersistentMessage(
            f"当前类别：{type_label} · 来源：{origin_label} · 可见 {vis_items} 项"
            f"（共 {len(ITEMS)} 个控件入口，来自 {self._total_demo_pages} 个演示页） · 已选择：{sel_text}"
        )

    def _show_empty_state(self, counts: Dict[str, int]) -> None:
        self._teardown_preview(park_in_cache=False)
        self._active_item_id = ""
        self._active_entry_id = ""

        # Clear all stale right-side details per A05
        self.breadcrumbCategoryBtn.setText(self._type_label_map.get(self._active_type_id, "全部类别"))
        self.breadcrumbItemLabel.setText("")
        self.breadcrumbSepLabel.hide()
        self.parentOriginLabel.hide()
        self.entryTitleLabel.setText("")
        self.entrySummaryLabel.setText("")
        self.categoryTag.hide()
        self.originTag.hide()
        self.kindTag.hide()
        self.depTag.hide()
        self.codeView.clear()
        self.metaView.clear()
        self.copyCodeBtn.setEnabled(False)

        # Build context-aware recovery actions
        self.emptySearchState.clearActions()
        total_other = int(counts.get("ALL", 0))
        if self._active_type_id != "ALL" and total_other > 0:
            self.emptySearchState.setTitle("当前类别无匹配控件")
            self.emptySearchState.setDescription(
                f"其他功能类别中共有 {total_other} 个匹配项。可扩大至全部类别继续查找。"
            )
            self.emptySearchState.setPrimaryAction(
                "在全部类别中搜索",
                self.searchAllCategories,
                icon=FluentIcon.SEARCH,
            )
            if self._active_origin != "ALL":
                self.emptySearchState.setSecondaryAction("全部来源", self.searchAllOrigins)
                self.emptySearchState.addAction("重置筛选", self.resetFilters)
            else:
                self.emptySearchState.setSecondaryAction("重置筛选", self.resetFilters)
        else:
            self.emptySearchState.setTitle("当前筛选无结果")
            if self._active_origin != "ALL":
                origin_label = ORIGIN_LABELS.get(self._active_origin, self._active_origin)
                all_origin_res = select_state(
                    type_id=self._active_type_id,
                    origin="ALL",
                    query=self._search_text,
                    current_id="",
                    recent={},
                )
                origin_count = len(all_origin_res.get("visible", ()))
                if origin_count > 0:
                    self.emptySearchState.setDescription(
                        f"在来源「{origin_label}」下无匹配项；全部来源下有 {origin_count} 个匹配项。"
                    )
                    self.emptySearchState.setPrimaryAction(
                        "全部来源",
                        self.searchAllOrigins,
                        icon=FluentIcon.FILTER,
                    )
                    self.emptySearchState.setSecondaryAction("重置筛选", self.resetFilters)
                else:
                    self.emptySearchState.setDescription("请尝试更短的关键词，或重置全部筛选条件。")
                    self.emptySearchState.setPrimaryAction(
                        "重置筛选",
                        self.resetFilters,
                        icon=FluentIcon.SYNC,
                    )
                    if self._search_text.strip():
                        self.emptySearchState.setSecondaryAction("清空搜索", lambda: self.setSearchText(""))
            elif self._search_text.strip():
                self.emptySearchState.setDescription(
                    f"未找到与「{self._search_text.strip()}」匹配的控件，请更换关键词或重置筛选。"
                )
                self.emptySearchState.setPrimaryAction(
                    "清空搜索",
                    lambda: self.setSearchText(""),
                    icon=FluentIcon.CLOSE,
                )
                if self._active_type_id != "ALL":
                    self.emptySearchState.setSecondaryAction("重置筛选", self.resetFilters)
            else:
                self.emptySearchState.setDescription("请调整筛选条件。")
                self.emptySearchState.setPrimaryAction(
                    "重置筛选",
                    self.resetFilters,
                    icon=FluentIcon.SYNC,
                )

        self.previewStack.setCurrentWidget(self.emptySearchState)

    def _current_style_signature(self) -> Tuple:
        return (
            Theme.DARK.value if isDarkThemeMode() else Theme.LIGHT.value,
            qconfig.themeColor.value.name().lower(),
            density().value,
            isReducedMotion(),
        )

    def _trim_preview_cache(self) -> None:
        while len(self._preview_cache) > self._max_cached_pages:
            _evicted_id, (evicted_widget, _sig) = self._preview_cache.popitem(last=False)
            self._lifecycle_stats["evicted"] += 1
            _dispose_preview_widget(evicted_widget)
            self._lifecycle_stats["destroyed"] += 1

    def _evict_all_cached_instances(self) -> None:
        self._cache_epoch += 1
        while self._preview_cache:
            _evicted_id, (evicted_widget, _sig) = self._preview_cache.popitem(last=False)
            _dispose_preview_widget(evicted_widget)
            self._lifecycle_stats["destroyed"] += 1

    def _resync_cached_preview(self, preview: QWidget, cached_sig: Tuple) -> None:
        cur_sig = self._current_style_signature()
        if cur_sig != cached_sig:
            resync = getattr(preview, "syncTheme", None) or getattr(preview, "_apply_style", None)
            if callable(resync):
                try:
                    resync()
                except Exception:
                    pass
            try:
                preview.update()
            except RuntimeError:
                pass

    def _teardown_preview(self, *, park_in_cache: bool = False) -> None:
        if self._current_preview is None:
            return
        old = self._current_preview
        old_item_id = self._active_item_id
        self._current_preview = None

        item = BY_ID.get(old_item_id) if old_item_id else None
        is_heavy = (
            item is None
            or _is_heavy_item(item)
            or bool(getattr(old, "_disable_gallery_cache", False))
        )

        # Save lightweight state keyed by itemId in state / lru modes
        if not is_heavy and self._cache_mode in ("state", "lru"):
            st = _capture_lightweight_state(old)
            if st is not None:
                self._saved_states[old_item_id] = st
                self._lifecycle_stats["state_saved"] += 1

        # Park inactive lightweight instance in bounded LRU cache keyed by itemId
        if (
            park_in_cache
            and not is_heavy
            and self._cache_mode == "lru"
            and self._max_cached_pages > 0
            and old_item_id
            and not self._cleaned
        ):
            self._previewHolderLayout.removeWidget(old)
            old.hide()
            self._preview_cache[old_item_id] = (old, self._current_style_signature())
            self._preview_cache.move_to_end(old_item_id)
            self._trim_preview_cache()
            return

        self._previewHolderLayout.removeWidget(old)
        _dispose_preview_widget(old)
        self._lifecycle_stats["destroyed"] += 1
        if is_heavy:
            self._lifecycle_stats["heavy_destroyed"] += 1

    def _owns_load(self, generation: int, item_id: str, preview: QWidget) -> bool:
        return (
            not self._cleaned
            and generation == self._entry_generation
            and self._active_item_id == item_id
            and self._current_preview is preview
        )

    def _load_item(self, item_id: str) -> None:
        item = BY_ID.get(item_id)
        if item is None:
            return
        if item_id == self._active_item_id and self._current_preview is not None:
            self.previewStack.setCurrentWidget(self.previewHolder)
            return

        prev_entry_id = self._active_entry_id
        new_entry_id = str(item.get("entryId", item_id))
        parent_changed = new_entry_id != prev_entry_id

        self._entry_generation += 1
        gen = self._entry_generation
        version = self._selection_version

        def _stale() -> bool:
            return self._cleaned or gen != self._entry_generation or version != self._selection_version

        # Reserve cached target before teardown so parking the outgoing page
        # cannot evict the very page we are switching to at maxCachedPages.
        cached = self._preview_cache.pop(item_id, None)
        cache_epoch = self._cache_epoch

        def _discard_reserved() -> None:
            nonlocal cached
            if cached is not None:
                widget, _sig = cached
                cached = None
                _dispose_preview_widget(widget)
                self._lifecycle_stats["destroyed"] += 1

        def _reserved_invalidated() -> bool:
            return (
                cached is not None
                and (
                    self._cache_mode != "lru"
                    or self._max_cached_pages == 0
                    or cache_epoch != self._cache_epoch
                )
            )

        self._teardown_preview(park_in_cache=True)
        if _stale():
            _discard_reserved()
            return
        self._active_item_id = item_id
        self._active_entry_id = new_entry_id

        display_name = str(item.get("displayName") or item.get("title") or item_id)
        type_id = str(item.get("typeId", ""))
        type_label = self._type_label_map.get(type_id, str(item.get("category", "")))
        origin = str(item.get("origin", "custom"))
        origin_map = {
            "custom": ("二开", TagVariant.ACCENT),
            "enhanced": ("增强", TagVariant.SUCCESS),
            "official": ("官方", TagVariant.NEUTRAL),
        }
        o_text, o_var = origin_map.get(origin, ("二开", TagVariant.NEUTRAL))
        kind = str(item.get("kind", "control"))
        kind_text = KIND_LABELS.get(kind, "")
        extra_dep = str(item.get("extraDep", "") or "").strip()

        # Update breadcrumb & title header
        self.breadcrumbCategoryBtn.setText(type_label)
        self.breadcrumbSepLabel.show()
        self.breadcrumbItemLabel.setText(display_name)
        parent_title = str(item.get("title", "")).strip()
        if item_id != new_entry_id and parent_title and parent_title != display_name:
            self.parentOriginLabel.setText(f"· 所属演示：{parent_title}")
            self.parentOriginLabel.show()
        else:
            self.parentOriginLabel.hide()

        self.entryTitleLabel.setText(display_name)
        self.entrySummaryLabel.setText(str(item.get("summary", "") or ""))
        self.categoryTag.setText(type_label)
        self.categoryTag.show()
        self.originTag.setText(o_text)
        self.originTag.setVariant(o_var)
        self.originTag.show()

        if kind_text:
            self.kindTag.setText(kind_text)
            self.kindTag.show()
        else:
            self.kindTag.hide()

        if extra_dep:
            self.depTag.setText(f"可选依赖：{extra_dep}")
            self.depTag.show()
        else:
            self.depTag.hide()

        self.codeView.setPlainText(str(item.get("code", "") or "").rstrip("\n"))
        aliases = item.get("aliases") or []
        alias_str = "、".join(str(a) for a in aliases) if aliases else "无"
        meta_lines = [
            f"控件入口 ID：{item_id}",
            f"所属演示 ID：{new_entry_id}",
            f"功能类别：{type_label} ({type_id})",
            f"来源：{o_text} ({origin})",
            f"形式：{kind_text or '单控件'} ({kind})",
            f"别名：{alias_str}",
            f"模块：{item.get('module', '')}",
            f"导入：{item.get('importPath', '')}",
            f"构造签名：{item.get('signature', '')}",
            f"常用方法：{item.get('methods', '')}",
            f"信号：{item.get('signals', '')}",
            f"可选依赖：{extra_dep or '无'}",
            f"目标键：{item.get('targetKey', '') or '默认（原始演示）'}",
            f"文档截图：{item.get('screenshot') or '官方页面（见 docs/site 官方控件页）'}",
        ]
        self.metaView.setPlainText("\n".join(meta_lines))
        self.copyCodeBtn.setEnabled(bool(self.codeView.toPlainText().strip()))
        if _stale():
            _discard_reserved()
            return
        if _reserved_invalidated():
            _discard_reserved()

        if cached is not None:
            preview, cached_sig = cached
            cached = None
            self._lifecycle_stats["reused"] += 1
            self._current_preview = preview
            self._previewHolderLayout.addWidget(preview, 1)
            preview.show()
            self._resync_cached_preview(preview, cached_sig)
            if not self._owns_load(gen, item_id, preview):
                return
        else:
            preview = _create_item_preview(item, self.previewHolder)
            if _stale():
                _dispose_preview_widget(preview)
                return
            self._lifecycle_stats["created"] += 1
            self._current_preview = preview
            self._previewHolderLayout.addWidget(preview, 1)
            if self._cache_mode in ("state", "lru") and item_id in self._saved_states:
                if _restore_lightweight_state(preview, self._saved_states.get(item_id)):
                    self._lifecycle_stats["state_restored"] += 1
            if not self._owns_load(gen, item_id, preview):
                return

        self.previewStack.setCurrentWidget(self.previewHolder)
        if not self._owns_load(gen, item_id, preview):
            return
        self.statusBar.showMessage(f"已打开：{display_name}", 1800)

        # itemSelected fires on every effective item switch; entrySelected ONLY when parent changes.
        # A slot connected to itemSelected may synchronously switch selection; never emit a stale
        # entrySelected for a parent that is no longer active.
        self.itemSelected.emit(item_id)
        if parent_changed and not self._cleaned and self._active_entry_id == new_entry_id:
            self.entrySelected.emit(new_entry_id)

    def copyCurrentCode(self) -> str:
        code = self.codeView.toPlainText()
        if not code:
            return ""
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(code)
        self.statusBar.showMessage("示例代码已复制到剪贴板", 2200)
        self.codeCopied.emit(code)
        return code

    # ------------------------------------------------------------------
    # Live design parameters
    # ------------------------------------------------------------------
    def _sync_param_controls(self, *_args) -> None:
        if self._cleaned:
            return
        cur_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
        for i in range(self.themeCombo.count()):
            if self.themeCombo.itemData(i) == cur_theme:
                if self.themeCombo.currentIndex() != i:
                    self.themeCombo.blockSignals(True)
                    self.themeCombo.setCurrentIndex(i)
                    self.themeCombo.blockSignals(False)
                break

        cur_accent = qconfig.themeColor.value.name().lower()
        for i in range(self.accentCombo.count()):
            if str(self.accentCombo.itemData(i)).lower() == cur_accent:
                if self.accentCombo.currentIndex() != i:
                    self.accentCombo.blockSignals(True)
                    self.accentCombo.setCurrentIndex(i)
                    self.accentCombo.blockSignals(False)
                break

        self._sync_density_combo()

        cur_rm = isReducedMotion()
        if self.reducedMotionSwitch.isChecked() != cur_rm:
            self.reducedMotionSwitch.blockSignals(True)
            self.reducedMotionSwitch.setChecked(cur_rm)
            self.reducedMotionSwitch.blockSignals(False)

    def _sync_density_combo(self) -> None:
        cur = density()
        for i in range(self.densityCombo.count()):
            if self.densityCombo.itemData(i) == cur:
                if self.densityCombo.currentIndex() != i:
                    self.densityCombo.blockSignals(True)
                    self.densityCombo.setCurrentIndex(i)
                    self.densityCombo.blockSignals(False)
                return

    def _on_theme_changed(self, idx: int) -> None:
        theme = self.themeCombo.itemData(idx)
        if isinstance(theme, Theme):
            setTheme(theme)

    def _on_accent_changed(self, idx: int) -> None:
        hex_val = self.accentCombo.itemData(idx)
        if isinstance(hex_val, str):
            setThemeColor(hex_val)

    def _on_density_changed(self, idx: int) -> None:
        mode = self.densityCombo.itemData(idx)
        if isinstance(mode, DensityMode):
            setDensity(mode)

    def openWindowMaterialPage(self) -> bool:
        """Navigate directly to the Window & Material acceptance page from anywhere in Gallery."""
        target_id = "drawer-window/window-material"
        if target_id not in BY_ID:
            return False
        self.sidebar.cancelPendingSearch()
        if target_id not in self._visible_item_ids:
            self._active_type_id = "windows"
            self._active_origin = "ALL"
            self._search_text = ""
        self._commit_state(preferred_id=target_id, sync_search_text=True, record_item_type=True)
        return self._active_item_id == target_id

    def materialController(self) -> Any:
        return self._material_controller

    def materialSnapshot(self) -> Any:
        return self._material_snapshot

    def _attach_material_controller(self) -> Any:
        if self._cleaned or self._material_controller is not None:
            return self._material_controller
        from qfluentwidgets.components.theme_designer.material_bridge import get_controller_for

        ctrl = get_controller_for(self, factory=self._controller_factory)
        if ctrl is not None:
            self._material_controller = ctrl
            sig = getattr(ctrl, "resultChanged", None)
            if sig is not None:
                sig.connect(self._on_material_result_changed)
        return ctrl

    def _on_material_result_changed(self, _result: Any) -> None:
        if not self._cleaned:
            self._apply_style()

    def openThemeDesigner(self):
        """Open the standalone M13 Theme Designer dialog from the top parameter bar."""
        from qfluentwidgets.components.theme_designer.designer_window import ThemeDesignerDialog

        if self._theme_designer_dialog is not None:
            try:
                self._theme_designer_dialog.show()
                self._theme_designer_dialog.raise_()
                self._theme_designer_dialog.activateWindow()
                return self._theme_designer_dialog
            except RuntimeError:
                self._theme_designer_dialog = None

        dlg = ThemeDesignerDialog(
            self,
            controllerFactory=self._controller_factory,
            surfaceResolver=self._surface_resolver,
            effectsChecker=self._effects_checker,
            trackedWindows=[self],
        )
        dlg.designer.applied.connect(lambda _d: self._apply_style())
        dlg.finished.connect(lambda _r: setattr(self, "_theme_designer_dialog", None))
        dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        self._theme_designer_dialog = dlg
        dlg.show()
        return dlg

    def paintEvent(self, event) -> None:
        if self._backdrop_active or self.property("_m13NativeBackdropActive"):
            from PySide6.QtGui import QPainter

            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def _on_reduced_motion_changed(self, checked: bool) -> None:
        setReducedMotion(bool(checked))

    def _apply_style(self, *_args) -> None:
        if self._cleaned:
            return
        self._sync_param_controls()
        from qfluentwidgets.common.design_tokens import MaterialMode, materialMode
        from qfluentwidgets.common.theme_a11y import apply_window_material_effect
        from qfluentwidgets.components.theme_designer.material_bridge import (
            extract_material_snapshot,
            get_surface_color,
        )

        ctrl = self._attach_material_controller()
        if ctrl is not None:
            snap = extract_material_snapshot(
                self,
                controller=ctrl,
                effects_checker=self._effects_checker,
            )
            self._material_snapshot = snap
            backdrop_active = snap.isTranslucentBackdropActive()
        else:
            cur_mat = materialMode()
            prev_backdrop = bool(self.property("_m13NativeBackdropActive"))
            res = None
            if cur_mat in (MaterialMode.MICA, MaterialMode.ACRYLIC) or prev_backdrop:
                res = apply_window_material_effect(self, cur_mat, is_dark=isDarkThemeMode())
            snap = extract_material_snapshot(
                self,
                result=res,
                effects_checker=self._effects_checker,
            )
            self._material_snapshot = snap
            backdrop_active = snap.isTranslucentBackdropActive()

        self._backdrop_active = backdrop_active

        base_c, _ = get_surface_color(
            self, "base", "normal",
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        nav_c, _ = get_surface_color(
            self, "nav", "normal",
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        card_c, _ = get_surface_color(
            self, "card", "normal",
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        bg = colorToQss(base_c)
        alt = colorToQss(nav_c)
        surface = colorToQss(card_c)
        win_bg = "transparent" if backdrop_active else bg
        ws_bg = "transparent" if backdrop_active else bg
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=self))
        radius = designMetric("containerRadius", self, 8)
        ctrl_radius = designMetric("controlRadius", self, 4)

        from qfluentwidgets.common.theme_qss_adapter import build_scrollbar_qss

        border_strong = colorToQss(semanticColor(SemanticColor.BORDER_STRONG, widget=self))
        self.setStyleSheet(
            f"#LiberGalleryWindow {{ background-color: {win_bg}; }}"
            f"#GalleryParamBar, #GalleryParamBarInner {{ background-color: {alt}; }}"
            f"#GalleryParamBar {{ border-bottom: 1px solid {border}; }}"
            f"#GalleryParamBar QScrollBar:horizontal {{ background: transparent; height: 4px; margin: 0 4px; border: none; }}"
            f"#GalleryParamBar QScrollBar::handle:horizontal {{ background: {border_strong}; border-radius: 2px; min-width: 24px; }}"
            f"#GalleryParamBar QScrollBar::add-line:horizontal, #GalleryParamBar QScrollBar::sub-line:horizontal {{ width: 0px; background: transparent; border: none; }}"
            f"#GalleryParamBar QScrollBar::add-page:horizontal, #GalleryParamBar QScrollBar::sub-page:horizontal {{ background: transparent; }}"
            f"#GalleryWorkspace {{ background-color: {ws_bg}; }}"
            f"#GalleryPreviewStage #GalleryNumberEditor:enabled {{ color: {fg}; }}"
            f"#GalleryPreviewStage #GalleryCardCaption {{ color: {sec}; }}"
            f"#GalleryPreviewStage {{ background-color: {surface}; border: 1px solid {border}; border-radius: {radius}px; }}"
            f"#GalleryParamBar QLabel, #GalleryBrandLabel, #GalleryEntryTitle, #GalleryBreadcrumbItem {{ color: {fg}; background: transparent; }}"
            f"#GalleryBrandSubtitle, #GalleryBreadcrumbSep, #GalleryParentHint, #GalleryEntrySummary {{ color: {sec}; background: transparent; }}"
            f"#GalleryBreadcrumbCat {{ color: {accent}; background: transparent; border: none; padding: 2px 4px; border-radius: {ctrl_radius}px; }}"
            f"#GalleryBreadcrumbCat:hover {{ background-color: {hover}; }}"
            f"#GalleryMainSplitter::handle {{ background: transparent; }}"
            f"#GalleryMainSplitter::handle:hover {{ background-color: {border}; }}"
            f"#GalleryRightSplitter::handle {{ background: transparent; }}"
            f"#GalleryRightSplitter::handle:hover {{ background-color: {border}; border-radius: 2px; }}"
            f"#GalleryCodeView, #GalleryMetaView {{ background-color: {alt}; border: none; border-radius: {radius}px; color: {fg}; padding: 8px; }}"
            f"#GalleryDetailTabs::pane {{ background-color: {alt}; border: 1px solid {border}; border-radius: {radius}px; top: -1px; }}"
            f"#GalleryDetailTabs > QTabBar {{ background-color: transparent; }}"
            f"#GalleryDetailTabs > QTabBar::tab {{ background-color: transparent; color: {sec}; border: none; border-bottom: 2px solid transparent; padding: 6px 14px; margin-right: 4px; }}"
            f"#GalleryDetailTabs > QTabBar::tab:hover {{ background-color: {hover}; color: {fg}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}"
            f"#GalleryDetailTabs > QTabBar::tab:selected {{ background-color: {surface}; color: {fg}; border-bottom: 2px solid {accent}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}\n"
            + build_scrollbar_qss(self, scope="#GalleryDetailTabs")
        )

        bf = getFont(15)
        bf.setBold(True)
        self.brandLabel.setFont(bf)
        self.brandSubtitle.setFont(getFont(12))

        tf = getFont(18)
        tf.setBold(True)
        self.entryTitleLabel.setFont(tf)
        self.entrySummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        bc_f = getFont(13)
        self.breadcrumbCategoryBtn.setFont(bc_f)
        self.breadcrumbSepLabel.setFont(bc_f)
        self.breadcrumbItemLabel.setFont(bc_f)
        self.parentOriginLabel.setFont(getFont(12))

        self.paramBar.setFixedHeight(max(48, self._paramInner.sizeHint().height()))
        self.sidebar.refreshTheme()
        if self._current_preview is not None:
            sync_fn = getattr(self._current_preview, "syncTheme", None)
            if callable(sync_fn):
                try:
                    sync_fn()
                except Exception:
                    pass
            try:
                self._current_preview.update()
            except RuntimeError:
                pass

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self._entry_generation += 1
        self._selection_version += 1
        self.sidebar.cancelPendingSearch()
        try:
            qconfig.themeChanged.disconnect(self._sync_param_controls)
        except (RuntimeError, TypeError):
            pass
        if self._material_controller is not None:
            sig = getattr(self._material_controller, "resultChanged", None)
            if sig is not None:
                try:
                    sig.disconnect(self._on_material_result_changed)
                except (RuntimeError, TypeError):
                    pass
            self._material_controller = None
        if self._theme_designer_dialog is not None:
            try:
                self._theme_designer_dialog.close()
            except RuntimeError:
                pass
            self._theme_designer_dialog = None
        try:
            qconfig.themeColorChanged.disconnect(self._sync_param_controls)
        except (RuntimeError, TypeError):
            pass
        self._teardown_preview(park_in_cache=False)
        self._evict_all_cached_instances()
        self._saved_states.clear()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # M17.2 Property editor tab (bound by itemId so sub-items never collide)
    # ------------------------------------------------------------------
    def _init_property_tab(self) -> None:
        from .property_panel import GalleryPropertyPanel

        self.propertyPanel = GalleryPropertyPanel(
            self.detailTabs,
            on_code_updated=self._on_property_code_updated,
            on_status=lambda msg: self.statusBar.showMessage(msg, 2200),
        )
        self.detailTabs.addTab(self.propertyPanel, "属性")
        self.itemSelected.connect(self._on_item_selected_for_properties)
        self.previewStack.currentChanged.connect(self._on_preview_stack_changed_for_properties)

    def _on_item_selected_for_properties(self, item_id: str) -> None:
        if getattr(self, "_cleaned", False):
            return
        self.propertyPanel.bindEntry(item_id, self._current_preview)

    def _on_preview_stack_changed_for_properties(self, _index: int) -> None:
        if getattr(self, "_cleaned", False):
            return
        if self.previewStack.currentWidget() is self.emptySearchState:
            self.propertyPanel.bindEntry("", None)

    def _on_property_code_updated(self, code: str) -> None:
        if getattr(self, "_cleaned", False):
            return
        # Guard: never allow a parent/stale property schema to overwrite a sub-item's code
        if self.propertyPanel.currentSchema() is None:
            return
        if getattr(self.propertyPanel, "_entry_id", "") != self._active_item_id:
            return
        self.codeView.setPlainText(code.rstrip("\n"))

    def exportThemeJson(self) -> str:
        return self.propertyPanel.exportThemeJson()
