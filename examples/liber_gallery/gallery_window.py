# coding:utf-8
"""Unified desktop Gallery window for PySide6-Fluent-Widgets-Liber (Plan 4.2)."""

from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    ComboBox,
    DensityMode,
    EmptyState,
    FluentIcon,
    PrimaryPushButton,
    PushButton,
    SearchLineEdit,
    SemanticColor,
    StatusBar,
    SwitchButton,
    Tag,
    TagVariant,
    Theme,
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
from .catalog import ALL_CATEGORIES, ALL_ENTRIES, CATALOG, CATEGORIES, OFFICIAL_DEMOS, get_any_entry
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


def _is_heavy_entry(entry: Dict[str, Any]) -> bool:
    """Return True for entries that should never remain alive while inactive."""
    eid = str(entry.get("id", ""))
    if eid in _HEAVY_ENTRY_IDS:
        return True
    if str(entry.get("categoryId", "")) in _HEAVY_CATEGORIES:
        return True
    dep = str(entry.get("extraDep", "")).lower()
    if any(kw in dep for kw in _HEAVY_DEP_KEYWORDS):
        return True
    return False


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
    """Desktop Gallery showcasing all 9 categories with live design parameters."""

    entrySelected = Signal(str)
    codeCopied = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        initialEntryId: str = "file-manager-page",
        cacheMode: str = "lru",
        maxCachedPages: int = 2,
    ):
        super().__init__(parent)
        self.setObjectName("LiberGalleryWindow")
        self.setWindowTitle("PySide6-Fluent-Widgets-Liber · 统一组件 Gallery")
        logo_icon = official_logo_icon()
        if not logo_icon.isNull():
            self.setWindowIcon(logo_icon)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(1280, 820)

        if cacheMode not in ("none", "state", "lru"):
            raise ValueError(f"Unsupported cacheMode: {cacheMode!r}")
        self._cache_mode: str = cacheMode
        self._max_cached_pages: int = max(0, int(maxCachedPages))
        self._preview_cache: "OrderedDict[str, Tuple[QWidget, Tuple]]" = OrderedDict()
        self._saved_states: Dict[str, Dict[str, Any]] = {}
        self._entry_generation: int = 0
        self._lifecycle_stats: Dict[str, int] = {
            "created": 0,
            "reused": 0,
            "destroyed": 0,
            "heavy_destroyed": 0,
            "evicted": 0,
            "state_saved": 0,
            "state_restored": 0,
        }

        self._active_category_id: str = "ALL"
        self._active_origin: str = "ALL"
        self._active_entry_id: str = ""
        self._current_preview: Optional[QWidget] = None
        self._search_text: str = ""
        self._cleaned = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Top parameter bar ----
        self.paramBar = QWidget(self)
        self.paramBar.setObjectName("GalleryParamBar")
        self.paramBar.setAttribute(Qt.WA_StyledBackground, True)
        pb = QHBoxLayout(self.paramBar)
        pb.setContentsMargins(14, 8, 14, 8)
        pb.setSpacing(10)

        self.brandLabel = QLabel("Liber Gallery", self.paramBar)
        pb.addWidget(self.brandLabel)
        pb.addStretch(1)

        pb.addWidget(QLabel("主题：", self.paramBar))
        self.themeCombo = ComboBox(self.paramBar)
        self.themeCombo.addItem("浅色", userData=Theme.LIGHT)
        self.themeCombo.addItem("深色", userData=Theme.DARK)
        self.themeCombo.setCurrentIndex(1 if isDarkThemeMode() else 0)
        self.themeCombo.setAccessibleName("切换主题")
        self.themeCombo.currentIndexChanged.connect(self._on_theme_changed)
        pb.addWidget(self.themeCombo)

        pb.addWidget(QLabel("强调色：", self.paramBar))
        self.accentCombo = ComboBox(self.paramBar)
        for hex_val, name in ACCENT_PRESETS:
            self.accentCombo.addItem(name, userData=hex_val)
        self.accentCombo.setAccessibleName("选择强调色")
        self.accentCombo.currentIndexChanged.connect(self._on_accent_changed)
        pb.addWidget(self.accentCombo)

        pb.addWidget(QLabel("密度：", self.paramBar))
        self.densityCombo = ComboBox(self.paramBar)
        for mode, label in (
            (DensityMode.COMPACT, "紧凑"),
            (DensityMode.STANDARD, "标准"),
            (DensityMode.COMFORTABLE, "宽松"),
        ):
            self.densityCombo.addItem(label, userData=mode)
        self._sync_density_combo()
        self.densityCombo.setAccessibleName("切换密度")
        self.densityCombo.currentIndexChanged.connect(self._on_density_changed)
        pb.addWidget(self.densityCombo)

        pb.addWidget(QLabel("减少动效：", self.paramBar))
        self.reducedMotionSwitch = SwitchButton(self.paramBar)
        self.reducedMotionSwitch.setChecked(isReducedMotion())
        self.reducedMotionSwitch.setAccessibleName("减少动效")
        self.reducedMotionSwitch.checkedChanged.connect(self._on_reduced_motion_changed)
        pb.addWidget(self.reducedMotionSwitch)

        self.themeDesignerBtn = PushButton("主题设计器", self.paramBar, FluentIcon.PALETTE)
        self.themeDesignerBtn.setAccessibleName("打开主题设计器")
        self.themeDesignerBtn.setToolTip("打开 M13 主题设计器（隔离预览、草稿导入导出、撤销与回滚）")
        self.themeDesignerBtn.clicked.connect(self.openThemeDesigner)
        pb.addWidget(self.themeDesignerBtn)
        self._theme_designer_dialog = None
        root.addWidget(self.paramBar)

        # ---- Main splitter: left nav | right workspace ----
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)

        # Left sidebar
        left = QWidget(self.splitter)
        left.setObjectName("GallerySidebar")
        left.setAttribute(Qt.WA_StyledBackground, True)
        left.setMinimumWidth(220)
        left.setMaximumWidth(320)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        self.searchEdit = SearchLineEdit(left)
        self.searchEdit.setPlaceholderText("搜索组件… (Ctrl+K)")
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setAccessibleName("搜索 Gallery 组件")
        self.searchEdit.textChanged.connect(self.setSearchText)
        ll.addWidget(self.searchEdit)

        self.originCombo = ComboBox(left)
        self.originCombo.setAccessibleName("按来源筛选")
        self.originCombo.addItem(f"全部来源 ({len(ALL_ENTRIES)})", userData="ALL")
        self.originCombo.addItem(f"官方控件 ({len(OFFICIAL_DEMOS)})", userData="official")
        enh_count = sum(1 for e in CATALOG if e.get("origin") == "enhanced")
        cus_count = sum(1 for e in CATALOG if e.get("origin") == "custom")
        self.originCombo.addItem(f"增强控件 ({enh_count})", userData="enhanced")
        self.originCombo.addItem(f"二开控件 ({cus_count})", userData="custom")
        self.originCombo.currentIndexChanged.connect(self._on_origin_changed)
        ll.addWidget(self.originCombo)

        self.categoryList = QListWidget(left)
        self.categoryList.setAccessibleName("组件分类")
        self.categoryList.setMaximumHeight(260)
        all_item = QListWidgetItem("全部分类")
        all_item.setData(Qt.UserRole, "ALL")
        self.categoryList.addItem(all_item)
        for cat in ALL_CATEGORIES:
            it = QListWidgetItem(cat["label"])
            it.setData(Qt.UserRole, cat["id"])
            it.setToolTip(cat["description"])
            self.categoryList.addItem(it)
        self.categoryList.setCurrentRow(0)
        self.categoryList.currentItemChanged.connect(self._on_category_changed)
        ll.addWidget(self.categoryList)

        self.entryList = QListWidget(left)
        self.entryList.setAccessibleName("组件示例列表")
        self.entryList.currentItemChanged.connect(self._on_entry_item_changed)
        self.entryList.itemActivated.connect(self._on_entry_item_activated)
        ll.addWidget(self.entryList, 1)

        # Right workspace
        right = QWidget(self.splitter)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 10, 14, 10)
        rl.setSpacing(8)

        # Entry header
        eh = QHBoxLayout()
        eh.setSpacing(8)
        self.entryTitleLabel = QLabel("", right)
        self.categoryTag = Tag("", variant=TagVariant.INFO, parent=right)
        self.originTag = Tag("", variant=TagVariant.NEUTRAL, parent=right)
        self.depTag = Tag("", variant=TagVariant.WARNING, parent=right)
        self.depTag.hide()
        eh.addWidget(self.entryTitleLabel)
        eh.addWidget(self.categoryTag)
        eh.addWidget(self.originTag)
        eh.addWidget(self.depTag)
        eh.addStretch(1)
        self.copyCodeBtn = PrimaryPushButton("复制代码", right, FluentIcon.COPY)
        self.copyCodeBtn.setAccessibleName("复制当前示例代码")
        self.copyCodeBtn.clicked.connect(self.copyCurrentCode)
        eh.addWidget(self.copyCodeBtn)
        rl.addLayout(eh)

        self.entrySummaryLabel = QLabel("", right)
        self.entrySummaryLabel.setWordWrap(True)
        rl.addWidget(self.entrySummaryLabel)

        # Vertical splitter: live preview | code & metadata
        self.rightSplitter = QSplitter(Qt.Vertical, right)
        self.rightSplitter.setChildrenCollapsible(False)

        self.previewStack = QStackedWidget(self.rightSplitter)
        self.emptySearchState = EmptyState(
            title="未找到匹配组件",
            description="请调整搜索关键词或切换左侧分类。",
            icon=FluentIcon.SEARCH,
            parent=self.previewStack,
        )
        self.emptySearchState.setPrimaryAction("清空搜索", lambda: self.setSearchText(""))
        self.previewHolder = QWidget(self.previewStack)
        self._previewHolderLayout = QVBoxLayout(self.previewHolder)
        self._previewHolderLayout.setContentsMargins(0, 0, 0, 0)
        self.previewStack.addWidget(self.emptySearchState)
        self.previewStack.addWidget(self.previewHolder)
        self.rightSplitter.addWidget(self.previewStack)

        self.detailTabs = QTabWidget(self.rightSplitter)
        self.detailTabs.setAccessibleName("代码与元数据")

        self.codeView = QPlainTextEdit(self.detailTabs)
        self.codeView.setReadOnly(True)
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(10)
        self.codeView.setFont(mono)
        self.detailTabs.addTab(self.codeView, "代码")

        self.metaView = QPlainTextEdit(self.detailTabs)
        self.metaView.setReadOnly(True)
        self.detailTabs.addTab(self.metaView, "元数据")

        self._init_property_tab()

        self.rightSplitter.addWidget(self.detailTabs)
        self.rightSplitter.setStretchFactor(0, 3)
        self.rightSplitter.setStretchFactor(1, 1)
        self.rightSplitter.setSizes([520, 175])
        rl.addWidget(self.rightSplitter, 1)

        self.splitter.addWidget(left)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([250, 1020])
        root.addWidget(self.splitter, 1)

        self.statusBar = StatusBar(self)
        self.statusBar.setPersistentMessage(
            f"共 {len(ALL_ENTRIES)} 个演示（官方 {len(OFFICIAL_DEMOS)} · 增强/二开 {len(CATALOG)}）"
        )
        root.addWidget(self.statusBar)

        # Keyboard shortcut: Ctrl+K focuses search
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._search_shortcut.activated.connect(self._focus_search)

        designTokens.subscribe(self, self._apply_style)
        qconfig.themeChanged.connect(self._sync_param_controls)
        qconfig.themeColorChanged.connect(self._sync_param_controls)
        self._apply_style()

        self._rebuild_entry_list(select_id=initialEntryId)

    # ------------------------------------------------------------------
    # Filtering / navigation
    # ------------------------------------------------------------------
    def _focus_search(self):
        self.searchEdit.setFocus()
        self.searchEdit.selectAll()

    def categories(self) -> List[Dict[str, str]]:
        return list(ALL_CATEGORIES)

    def visibleEntryIds(self) -> List[str]:
        return [
            self.entryList.item(i).data(Qt.UserRole)
            for i in range(self.entryList.count())
        ]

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

    def setCacheMode(self, mode: str, *, maxCachedPages: Optional[int] = None):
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

    def clearPreviewCache(self, *, clearStates: bool = True):
        """Dispose all inactive cached previews and optionally clear saved lightweight states."""
        self._evict_all_cached_instances()
        if clearStates:
            self._saved_states.clear()

    def _current_style_signature(self) -> Tuple:
        return (
            Theme.DARK.value if isDarkThemeMode() else Theme.LIGHT.value,
            qconfig.themeColor.value.name().lower(),
            density().value,
            isReducedMotion(),
        )

    def _trim_preview_cache(self):
        while len(self._preview_cache) > self._max_cached_pages:
            evicted_id, (evicted_widget, _sig) = self._preview_cache.popitem(last=False)
            self._lifecycle_stats["evicted"] += 1
            _dispose_preview_widget(evicted_widget)
            self._lifecycle_stats["destroyed"] += 1

    def _evict_all_cached_instances(self):
        while self._preview_cache:
            evicted_id, (evicted_widget, _sig) = self._preview_cache.popitem(last=False)
            _dispose_preview_widget(evicted_widget)
            self._lifecycle_stats["destroyed"] += 1

    def _resync_cached_preview(self, preview: QWidget, cached_sig: Tuple):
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

    def setOriginFilter(self, origin: str):
        target = origin or "ALL"
        for i in range(self.originCombo.count()):
            if self.originCombo.itemData(i) == target:
                self.originCombo.setCurrentIndex(i)
                return

    def _on_origin_changed(self, idx: int):
        val = self.originCombo.itemData(idx)
        self._active_origin = str(val) if val else "ALL"
        self._rebuild_entry_list(select_id=self._active_entry_id)

    def setCategory(self, category_id: str):
        cid = category_id or "ALL"
        for i in range(self.categoryList.count()):
            if self.categoryList.item(i).data(Qt.UserRole) == cid:
                self.categoryList.setCurrentRow(i)
                return

    def setSearchText(self, text: str):
        self._search_text = str(text or "")
        if self.searchEdit.text() != self._search_text:
            self.searchEdit.blockSignals(True)
            self.searchEdit.setText(self._search_text)
            self.searchEdit.blockSignals(False)
        self._rebuild_entry_list(select_id=self._active_entry_id)

    def selectEntry(self, entry_id: str) -> bool:
        for i in range(self.entryList.count()):
            item = self.entryList.item(i)
            if item.data(Qt.UserRole) == entry_id:
                self.entryList.setCurrentRow(i)
                return True
        return False

    def _filtered_entries(self) -> List[Dict[str, object]]:
        needle = self._search_text.strip().lower()
        result: List[Dict[str, object]] = []
        for entry in ALL_ENTRIES:
            if self._active_origin != "ALL" and str(entry.get("origin", "custom")) != self._active_origin:
                continue
            if self._active_category_id != "ALL" and entry["categoryId"] != self._active_category_id:
                continue
            if needle:
                hay = " ".join(
                    str(entry.get(k, ""))
                    for k in ("id", "title", "category", "summary", "module", "importPath", "keywords", "origin")
                ).lower()
                if needle not in hay:
                    continue
            result.append(entry)
        return result

    def _rebuild_entry_list(self, *, select_id: str = ""):
        entries = self._filtered_entries()
        self.entryList.blockSignals(True)
        self.entryList.clear()
        target_row = 0 if entries else -1
        origin_badges = {"official": "[官方] ", "enhanced": "[增强] ", "custom": "[二开] "}
        for i, entry in enumerate(entries):
            star = "★ " if entry.get("isComposite") else ""
            badge = origin_badges.get(str(entry.get("origin", "custom")), "")
            it = QListWidgetItem(f"{badge}{star}{entry['title']}")
            it.setData(Qt.UserRole, entry["id"])
            it.setToolTip(str(entry["summary"]))
            self.entryList.addItem(it)
            if entry["id"] == select_id:
                target_row = i
        if target_row >= 0:
            self.entryList.setCurrentRow(target_row)
        self.entryList.blockSignals(False)

        if target_row >= 0:
            self._load_entry(str(self.entryList.item(target_row).data(Qt.UserRole)))
        else:
            self._teardown_preview()
            self._active_entry_id = ""
            self.entryTitleLabel.setText("无匹配组件")
            self.entrySummaryLabel.setText("请更换关键词或分类筛选。")
            self.codeView.clear()
            self.metaView.clear()
            self.copyCodeBtn.setEnabled(False)
            self.previewStack.setCurrentWidget(self.emptySearchState)

    def _on_category_changed(self, current, _prev):
        if current is None:
            return
        self._active_category_id = str(current.data(Qt.UserRole))
        self._rebuild_entry_list(select_id=self._active_entry_id)

    def _on_entry_item_changed(self, current, _prev):
        if current is None:
            return
        self._load_entry(str(current.data(Qt.UserRole)))

    def _on_entry_item_activated(self, item):
        if item is not None:
            self._load_entry(str(item.data(Qt.UserRole)))

    def _teardown_preview(self, *, park_in_cache: bool = False):
        if self._current_preview is None:
            return
        old = self._current_preview
        old_id = self._active_entry_id
        self._current_preview = None

        entry = get_any_entry(old_id) if old_id else None
        is_heavy = (
            entry is None
            or _is_heavy_entry(entry)
            or bool(getattr(old, "_disable_gallery_cache", False))
        )

        # Save lightweight state for non-heavy entries in state / lru modes
        if not is_heavy and self._cache_mode in ("state", "lru"):
            st = _capture_lightweight_state(old)
            if st is not None:
                self._saved_states[old_id] = st
                self._lifecycle_stats["state_saved"] += 1

        # Park inactive lightweight instance in bounded LRU cache when allowed
        if (
            park_in_cache
            and not is_heavy
            and self._cache_mode == "lru"
            and self._max_cached_pages > 0
            and old_id
            and not self._cleaned
        ):
            self._previewHolderLayout.removeWidget(old)
            old.hide()
            self._preview_cache[old_id] = (old, self._current_style_signature())
            self._preview_cache.move_to_end(old_id)
            self._trim_preview_cache()
            return

        self._previewHolderLayout.removeWidget(old)
        _dispose_preview_widget(old)
        self._lifecycle_stats["destroyed"] += 1
        if is_heavy:
            self._lifecycle_stats["heavy_destroyed"] += 1

    def _load_entry(self, entry_id: str):
        entry = get_any_entry(entry_id)
        if entry is None:
            return
        if entry_id == self._active_entry_id and self._current_preview is not None:
            self.previewStack.setCurrentWidget(self.previewHolder)
            return

        self._entry_generation += 1
        self._teardown_preview(park_in_cache=True)
        self._active_entry_id = entry_id

        self.entryTitleLabel.setText(str(entry["title"]))
        self.entrySummaryLabel.setText(str(entry["summary"]))
        self.categoryTag.setText(str(entry["category"]))
        origin = str(entry.get("origin", "custom"))
        origin_map = {"custom": ("二开", TagVariant.ACCENT), "enhanced": ("增强", TagVariant.SUCCESS), "official": ("官方", TagVariant.NEUTRAL)}
        o_text, o_var = origin_map.get(origin, ("二开", TagVariant.NEUTRAL))
        self.originTag.setText(o_text)
        self.originTag.setVariant(o_var)

        extra_dep = str(entry.get("extraDep", "")).strip()
        if extra_dep:
            self.depTag.setText(extra_dep)
            self.depTag.show()
        else:
            self.depTag.hide()

        self.codeView.setPlainText(str(entry["code"]).rstrip("\n"))
        meta_lines = [
            f"ID：{entry['id']}",
            f"分类：{entry['category']} ({entry['categoryId']})",
            f"模块：{entry['module']}",
            f"导入：{entry['importPath']}",
            f"构造签名：{entry['signature']}",
            f"常用方法：{entry['methods']}",
            f"信号：{entry['signals']}",
            f"可选依赖：{extra_dep or '无'}",
            f"文档截图：{entry['screenshot'] or '官方页面（见 docs/site 官方控件页）'}",
        ]
        self.metaView.setPlainText("\n".join(meta_lines))
        self.copyCodeBtn.setEnabled(True)

        cached = self._preview_cache.pop(entry_id, None)
        if cached is not None:
            preview, cached_sig = cached
            self._lifecycle_stats["reused"] += 1
            self._current_preview = preview
            self._previewHolderLayout.addWidget(preview, 1)
            preview.show()
            self._resync_cached_preview(preview, cached_sig)
        else:
            preview = create_preview_widget(str(entry["previewFactory"]), self.previewHolder)
            self._lifecycle_stats["created"] += 1
            self._current_preview = preview
            self._previewHolderLayout.addWidget(preview, 1)
            if self._cache_mode in ("state", "lru") and entry_id in self._saved_states:
                if _restore_lightweight_state(preview, self._saved_states.get(entry_id)):
                    self._lifecycle_stats["state_restored"] += 1

        self.previewStack.setCurrentWidget(self.previewHolder)
        self.statusBar.showMessage(f"已打开：{entry['title']}", 2000)
        self.entrySelected.emit(entry_id)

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
    def _sync_param_controls(self, *_args):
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

    def _sync_density_combo(self):
        cur = density()
        for i in range(self.densityCombo.count()):
            if self.densityCombo.itemData(i) == cur:
                if self.densityCombo.currentIndex() != i:
                    self.densityCombo.blockSignals(True)
                    self.densityCombo.setCurrentIndex(i)
                    self.densityCombo.blockSignals(False)
                return

    def _on_theme_changed(self, idx: int):
        theme = self.themeCombo.itemData(idx)
        if isinstance(theme, Theme):
            setTheme(theme)

    def _on_accent_changed(self, idx: int):
        hex_val = self.accentCombo.itemData(idx)
        if isinstance(hex_val, str):
            setThemeColor(hex_val)

    def _on_density_changed(self, idx: int):
        mode = self.densityCombo.itemData(idx)
        if isinstance(mode, DensityMode):
            setDensity(mode)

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

        dlg = ThemeDesignerDialog(self)
        dlg.finished.connect(lambda _r: setattr(self, "_theme_designer_dialog", None))
        dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        self._theme_designer_dialog = dlg
        dlg.show()
        return dlg

    def _on_reduced_motion_changed(self, checked: bool):
        setReducedMotion(bool(checked))

    def _apply_style(self, *_args):
        if self._cleaned:
            return
        self._sync_param_controls()
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=self))
        radius = designMetric("cardRadius", self, 8)
        self.setStyleSheet(
            f"#LiberGalleryWindow {{ background-color: {bg}; }}"
            f"#GalleryParamBar {{ background-color: {alt}; border-bottom: 1px solid {border}; }}"
            f"#GallerySidebar {{ background-color: {alt}; border-right: 1px solid {border}; }}"
            f"#LiberGalleryWindow QLabel {{ color: {fg}; background: transparent; }}"
            f"QSplitter::handle {{ background-color: {border}; }}"
            f"QListWidget {{ background-color: transparent; border: 1px solid {border}; border-radius: {radius}px; color: {fg}; }}"
            f"QPlainTextEdit {{ background-color: {alt}; border: none; border-radius: {radius}px; color: {fg}; padding: 6px; }}"
            f"QTabWidget::pane {{ background-color: {alt}; border: 1px solid {border}; border-radius: {radius}px; top: -1px; }}"
            f"QTabBar {{ background-color: transparent; }}"
            f"QTabBar::tab {{ background-color: transparent; color: {sec}; border: none; border-bottom: 2px solid transparent; padding: 6px 14px; margin-right: 4px; }}"
            f"QTabBar::tab:hover {{ background-color: {hover}; color: {fg}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}"
            f"QTabBar::tab:selected {{ background-color: {surface}; color: {fg}; border-bottom: 2px solid {accent}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}"
        )
        bf = getFont(15)
        bf.setBold(True)
        self.brandLabel.setFont(bf)
        tf = getFont(17)
        tf.setBold(True)
        self.entryTitleLabel.setFont(tf)
        self.entrySummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")

    def cleanup(self):
        if self._cleaned:
            return
        self._cleaned = True
        self._entry_generation += 1
        try:
            qconfig.themeChanged.disconnect(self._sync_param_controls)
        except (RuntimeError, TypeError):
            pass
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

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # M17.2 Property editor tab (scoped to detailTabs area only)
    # ------------------------------------------------------------------
    def _init_property_tab(self):
        from .property_panel import GalleryPropertyPanel

        self.propertyPanel = GalleryPropertyPanel(
            self.detailTabs,
            on_code_updated=self._on_property_code_updated,
            on_status=lambda msg: self.statusBar.showMessage(msg, 2200),
        )
        self.detailTabs.addTab(self.propertyPanel, "属性")
        self.entrySelected.connect(self._on_entry_selected_for_properties)
        self.previewStack.currentChanged.connect(self._on_preview_stack_changed_for_properties)

    def _on_entry_selected_for_properties(self, entry_id: str):
        if getattr(self, "_cleaned", False):
            return
        self.propertyPanel.bindEntry(entry_id, self._current_preview)

    def _on_preview_stack_changed_for_properties(self, _index: int):
        if getattr(self, "_cleaned", False):
            return
        if self.previewStack.currentWidget() is self.emptySearchState:
            self.propertyPanel.bindEntry("", None)

    def _on_property_code_updated(self, code: str):
        if getattr(self, "_cleaned", False):
            return
        self.codeView.setPlainText(code.rstrip("\n"))

    def exportThemeJson(self) -> str:
        return self.propertyPanel.exportThemeJson()
