# coding:utf-8
"""Left navigation sidebar for Liber Gallery (G3).

Pure presentation + user-intent emitter:
- Fixed top zone: search box (Ctrl+K, debounced typing), source dropdown, reset button,
  and compact active-filter chips when non-default filters are active.
- Resizable vertical splitter:
  - Top pane: adaptive 2-column / 1-column functional category grid (auto-collapses
    into a compact "当前类别 ▾" toggle when height or width is tight).
  - Bottom pane: control list showing displayName + right-aligned source badge +
    "组合页" label for composite demos, with guaranteed >= 5 visible rows by default.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import weakref

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidgetItem,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    CaptionLabel,
    ComboBox,
    DragOnlySplitter,
    FluentIcon,
    PushButton,
    SearchLineEdit,
    SemanticColor,
    StrongBodyLabel,
    TransparentPushButton,
    colorToQss,
    designMetric,
    semanticColor,
)
from qfluentwidgets.common.font import getFont
from qfluentwidgets.common.material_surface import (
    subscribe_material_surface,
    surface_spec,
    unsubscribe_material_surface,
)
from qfluentwidgets.components.widgets._m3_utils import isQtValid

from ._sidebar_widgets import (
    CategoryGridWidget,
    EntryListWidget,
    ORIGIN_LABELS,
    ROLE_DISPLAY_NAME,
    ROLE_ENTRY_ID,
    ROLE_EXTRA_DEP,
    ROLE_IS_COMPOSITE,
    ROLE_ITEM_ID,
    ROLE_KIND,
    ROLE_ORIGIN,
    ROLE_SUMMARY,
    density_sidebar_metrics,
)


_SEARCH_DEBOUNCE_MS = 120
_AUTO_COLLAPSE_HEIGHT = 460
_AUTO_COLLAPSE_WIDTH = 225


class GallerySidebar(QWidget):
    """Left navigation pane combining search, source filter, category grid, and control list."""

    # Pure user-intent signals
    searchSubmitted = Signal(str)
    originSelected = Signal(str)
    categorySelected = Signal(str)
    itemChosen = Signal(str)
    itemReturnPressed = Signal(str)
    resetRequested = Signal()

    def __init__(
        self,
        types: List[Dict[str, str]],
        *,
        total_items: int = 0,
        origin_item_counts: Optional[Dict[str, int]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("GallerySidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("fluentSurfaceRole", "nav")

        self._types = list(types)
        self._type_label_map: Dict[str, str] = {"ALL": "全部类别"}
        for t in self._types:
            self._type_label_map[str(t["id"])] = str(t.get("label", t["id"]))

        self._origin_counts = dict(origin_item_counts or {})
        self._total_items = int(total_items)

        self._active_type_id = "ALL"
        self._active_origin = "ALL"
        self._active_query = ""
        self._visible_ids: List[str] = []
        self._active_item_id = ""
        self._suppress_list_signal = False
        self._categories_collapsed = False
        self._user_collapsed_categories: Optional[bool] = None
        self._auto_collapsed_categories = False

        # Debounce timer for user typing (programmatic setSearchText applies synchronously)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(_SEARCH_DEBOUNCE_MS)
        self._search_timer.timeout.connect(self._emit_pending_search)

        m = density_sidebar_metrics()
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(m["panelMargin"], m["panelMargin"], m["panelMargin"], m["panelMargin"])
        self._root.setSpacing(m["sectionGap"])

        # ---- Fixed top zone: search + origin dropdown + reset ----
        self.searchEdit = SearchLineEdit(self)
        self.searchEdit.setObjectName("GallerySearchEdit")
        self.searchEdit.setPlaceholderText("搜索控件… (Ctrl+K)")
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setAccessibleName("搜索 Gallery 控件")
        self.searchEdit.textEdited.connect(self._on_search_edited)
        self.searchEdit.clearSignal.connect(self._on_search_cleared)
        self.searchEdit.searchSignal.connect(self._on_search_immediate)
        self.searchEdit.returnPressed.connect(lambda: self._on_search_immediate(self.searchEdit.text()))
        self._root.addWidget(self.searchEdit)

        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, 0, 0, 0)
        filter_row.setSpacing(6)

        self.originCombo = ComboBox(self)
        self.originCombo.setObjectName("GalleryOriginCombo")
        self.originCombo.setAccessibleName("按来源筛选")
        self.originCombo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._populate_origin_combo()
        self.originCombo.currentIndexChanged.connect(self._on_origin_combo_changed)
        filter_row.addWidget(self.originCombo, 1)

        self.resetBtn = PushButton("重置", self)
        self.resetBtn.setObjectName("GalleryResetBtn")
        self.resetBtn.setAccessibleName("重置所有筛选条件")
        self.resetBtn.setToolTip("恢复全部类别、全部来源并清空搜索")
        self.resetBtn.setEnabled(False)
        self.resetBtn.setFixedWidth(56)
        self.resetBtn.clicked.connect(self.resetRequested.emit)
        filter_row.addWidget(self.resetBtn)
        self._root.addLayout(filter_row)

        # Compact active-filter indicator bar (visible only when a non-default filter is active)
        self.activeFilterBar = QWidget(self)
        self.activeFilterBar.setObjectName("GalleryActiveFilterBar")
        self.activeFilterBar.setAttribute(Qt.WA_StyledBackground, True)
        self._filter_bar_layout = QHBoxLayout(self.activeFilterBar)
        self._filter_bar_layout.setContentsMargins(8, 5, 8, 5)
        self._filter_bar_layout.setSpacing(4)
        self.activeFilterLabel = CaptionLabel("", self.activeFilterBar)
        self.activeFilterLabel.setWordWrap(True)
        self._filter_bar_layout.addWidget(self.activeFilterLabel, 1)
        self.activeFilterBar.hide()
        self._root.addWidget(self.activeFilterBar)

        # ---- Resizable vertical splitter: functional categories | control list ----
        self.sidebarSplitter = DragOnlySplitter(Qt.Vertical, self)
        self.sidebarSplitter.setObjectName("GallerySidebarSplitter")
        self.sidebarSplitter.setChildrenCollapsible(False)
        self.sidebarSplitter.setHandleWidth(5)

        # Top pane: category section
        self.categorySection = QWidget(self.sidebarSplitter)
        self.categorySection.setObjectName("GalleryCategorySection")
        self._cat_layout = QVBoxLayout(self.categorySection)
        self._cat_layout.setContentsMargins(0, 2, 0, 2)
        self._cat_layout.setSpacing(4)
        self._cat_layout.setAlignment(Qt.AlignTop)

        cat_head = QHBoxLayout()
        cat_head.setContentsMargins(2, 0, 0, 0)
        cat_head.setSpacing(4)
        self.categoryCaptionLabel = CaptionLabel("功能类别", self.categorySection)
        self.categoryCaptionLabel.setObjectName("GallerySectionCaption")
        cat_head.addWidget(self.categoryCaptionLabel, 1)

        self.categoryToggleBtn = TransparentPushButton("收起 ▴", self.categorySection)
        self.categoryToggleBtn.setObjectName("GalleryCategoryToggleBtn")
        self.categoryToggleBtn.setAccessibleName("收起或展开功能类别")
        self.categoryToggleBtn.setFixedHeight(24)
        self.categoryToggleBtn.clicked.connect(self.toggleCategoriesCollapsed)
        cat_head.addWidget(self.categoryToggleBtn)
        self._cat_layout.addLayout(cat_head)

        self.categoryGrid = CategoryGridWidget(self._types, self.categorySection)
        self.categoryGrid.categorySelected.connect(self.categorySelected.emit)
        self._cat_layout.addWidget(self.categoryGrid, 1)

        # Bottom pane: control list section
        self.listSection = QWidget(self.sidebarSplitter)
        self.listSection.setObjectName("GalleryListSection")
        el = QVBoxLayout(self.listSection)
        el.setContentsMargins(0, 6, 0, 0)
        el.setSpacing(4)

        list_head = QHBoxLayout()
        list_head.setContentsMargins(2, 0, 2, 0)
        list_head.setSpacing(4)
        self.listHeaderLabel = StrongBodyLabel("全部类别 · 0 项", self.listSection)
        self.listHeaderLabel.setObjectName("GalleryListHeader")
        list_head.addWidget(self.listHeaderLabel, 1)

        self.listOriginHint = CaptionLabel("", self.listSection)
        self.listOriginHint.setObjectName("GalleryListOriginHint")
        self.listOriginHint.hide()
        list_head.addWidget(self.listOriginHint)
        el.addLayout(list_head)

        self.entryList = EntryListWidget(self.listSection)
        self.entryList.currentItemChanged.connect(self._on_entry_current_changed)
        self.entryList.itemActivated.connect(self._on_entry_activated)
        self.entryList.itemClicked.connect(self._on_entry_activated)
        self.entryList.returnPressed.connect(self.itemReturnPressed.emit)
        self.entryList.setMinimumHeight(m["rowHeight"] * 5 + 8)
        el.addWidget(self.entryList, 1)

        self.listEmptyLabel = CaptionLabel("当前筛选无结果", self.listSection)
        self.listEmptyLabel.setObjectName("GalleryListEmptyLabel")
        self.listEmptyLabel.setAlignment(Qt.AlignCenter)
        self.listEmptyLabel.hide()
        el.addWidget(self.listEmptyLabel)

        self.sidebarSplitter.addWidget(self.categorySection)
        self.sidebarSplitter.addWidget(self.listSection)
        self.sidebarSplitter.setStretchFactor(0, 0)
        self.sidebarSplitter.setStretchFactor(1, 1)
        self.sidebarSplitter.setSizes([292, 356])
        self._root.addWidget(self.sidebarSplitter, 1)

        # Tab order per design doc 4.1
        self.setTabOrder(self.searchEdit, self.originCombo)
        self.setTabOrder(self.originCombo, self.resetBtn)
        self.setTabOrder(self.resetBtn, self.categoryToggleBtn)
        cat_tiles = self.categoryGrid.tiles()
        if cat_tiles:
            self.setTabOrder(self.categoryToggleBtn, cat_tiles[0])
            self.setTabOrder(cat_tiles[-1], self.entryList)

        self.refreshTheme()
        self._sync_category_toggle_text()
        subscribe_material_surface(self, self.refreshTheme)
        _self_ref = weakref.ref(self)

        def _cleanup_on_destroyed():
            w = _self_ref()
            if w is not None:
                w._cleanup_subscriptions()

        self.destroyed[()].connect(_cleanup_on_destroyed)

    def _cleanup_subscriptions(self, _obj=None) -> None:
        unsubscribe_material_surface(self)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, "entryList"):
            subscribe_material_surface(self, self.refreshTheme)
            self.refreshTheme()

    # ------------------------------------------------------------------
    # Origin combo & debounced search
    # ------------------------------------------------------------------
    def _populate_origin_combo(self) -> None:
        self.originCombo.blockSignals(True)
        self.originCombo.clear()
        total = self._total_items
        opts = [
            ("ALL", f"全部来源 ({total})" if total else "全部来源"),
            ("official", self._fmt_origin_opt("official")),
            ("enhanced", self._fmt_origin_opt("enhanced")),
            ("custom", self._fmt_origin_opt("custom")),
        ]
        for code, text in opts:
            self.originCombo.addItem(text, userData=code)
        self.originCombo.blockSignals(False)

    def _fmt_origin_opt(self, code: str) -> str:
        label = ORIGIN_LABELS.get(code, code)
        cnt = self._origin_counts.get(code)
        return f"{label} ({cnt})" if cnt is not None else label

    def _on_origin_combo_changed(self, idx: int) -> None:
        val = self.originCombo.itemData(idx)
        self.originSelected.emit(str(val) if val else "ALL")

    def _on_search_edited(self, text: str) -> None:
        if not text:
            self._search_timer.stop()
            self.searchSubmitted.emit("")
            return
        self._search_timer.start()

    def _on_search_cleared(self) -> None:
        self._search_timer.stop()
        self.searchSubmitted.emit("")

    def _on_search_immediate(self, text: str) -> None:
        self._search_timer.stop()
        self.searchSubmitted.emit(str(text or ""))

    def _emit_pending_search(self) -> None:
        self.searchSubmitted.emit(self.searchEdit.text())

    def cancelPendingSearch(self) -> None:
        self._search_timer.stop()

    def takePendingSearchText(self) -> Optional[str]:
        """Stop a pending debounce and return its uncommitted text, or None if inactive."""
        if not self._search_timer.isActive():
            return None
        self._search_timer.stop()
        return self.searchEdit.text()

    def flushPendingSearch(self) -> None:
        if self._search_timer.isActive():
            self._search_timer.stop()
            self.searchSubmitted.emit(self.searchEdit.text())

    # ------------------------------------------------------------------
    # Collapsible category zone (compact/narrow adaptation)
    # ------------------------------------------------------------------
    def isCategoriesCollapsed(self) -> bool:
        return self._categories_collapsed

    def setCategoriesCollapsed(self, collapsed: bool, *, user_initiated: bool = True) -> None:
        collapsed = bool(collapsed)
        if user_initiated:
            self._user_collapsed_categories = collapsed
        self._categories_collapsed = collapsed
        self.categoryGrid.setVisible(not collapsed)
        self._sync_category_toggle_text()
        if collapsed:
            self.categorySection.setMinimumHeight(30)
            self.categorySection.setMaximumHeight(32)
            total_h = max(240, self.sidebarSplitter.height())
            self.sidebarSplitter.setSizes([32, max(180, total_h - 32)])
        else:
            self.categorySection.setMinimumHeight(90)
            self.categorySection.setMaximumHeight(16777215)
            total_h = max(360, self.sidebarSplitter.height())
            cat_h = min(292, max(180, int(total_h * 0.44)))
            self.sidebarSplitter.setSizes([cat_h, max(180, total_h - cat_h)])

    def toggleCategoriesCollapsed(self) -> None:
        self.setCategoriesCollapsed(not self.isCategoriesCollapsed(), user_initiated=True)

    def _sync_category_toggle_text(self) -> None:
        type_label = self._type_label_map.get(self._active_type_id, "全部类别")
        if self.isCategoriesCollapsed():
            self.categoryToggleBtn.setText(f"{type_label} ▾")
            self.categoryToggleBtn.setAccessibleName(f"展开功能类别（当前：{type_label}）")
        else:
            self.categoryToggleBtn.setText("收起 ▴")
            self.categoryToggleBtn.setAccessibleName("收起功能类别")

    def _update_auto_collapse(self) -> None:
        should_collapse = self.height() < _AUTO_COLLAPSE_HEIGHT or self.width() < _AUTO_COLLAPSE_WIDTH
        if self._user_collapsed_categories is None:
            if should_collapse and not self._auto_collapsed_categories:
                self._auto_collapsed_categories = True
                self.setCategoriesCollapsed(True, user_initiated=False)
                return
            if not should_collapse and self._auto_collapsed_categories:
                self._auto_collapsed_categories = False
                self.setCategoriesCollapsed(False, user_initiated=False)
                return
        # Keep the header toggle in sync on first layout and after hidden/narrow restore,
        # even when the auto-collapse decision itself did not change.
        self._sync_category_toggle_text()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_auto_collapse()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._update_auto_collapse()

    # ------------------------------------------------------------------
    # State rendering (single atomic commit, never steals focus)
    # ------------------------------------------------------------------
    def applyState(
        self,
        *,
        type_id: str,
        origin: str,
        query: str,
        counts: Dict[str, int],
        visible_ids: List[str],
        selected_id: str,
        by_id: Dict[str, Dict[str, Any]],
        sync_search_text: bool = False,
    ) -> None:
        self._active_type_id = str(type_id or "ALL")
        self._active_origin = str(origin or "ALL")
        self._active_query = str(query or "")
        self._active_item_id = str(selected_id or "")

        # Keep searchEdit text synchronized only when caller explicitly requests it.
        # Any pending debounce is stale in that case and must never write back later.
        if sync_search_text:
            self._search_timer.stop()
            if self.searchEdit.text() != self._active_query:
                self.searchEdit.blockSignals(True)
                self.searchEdit.setText(self._active_query)
                self.searchEdit.blockSignals(False)

        # Sync originCombo silently
        for i in range(self.originCombo.count()):
            if str(self.originCombo.itemData(i)) == self._active_origin:
                if self.originCombo.currentIndex() != i:
                    self.originCombo.blockSignals(True)
                    self.originCombo.setCurrentIndex(i)
                    self.originCombo.blockSignals(False)
                break

        # Update categories grid
        self.categoryGrid.setCounts(counts)
        self.categoryGrid.setActiveType(self._active_type_id)
        self._sync_category_toggle_text()

        # Active filter indicator & reset button
        has_filter = (
            self._active_type_id != "ALL"
            or self._active_origin != "ALL"
            or bool(self._active_query.strip())
        )
        self.resetBtn.setEnabled(has_filter)
        active_parts: List[str] = []
        if self._active_type_id != "ALL":
            active_parts.append(f"类别：{self._type_label_map.get(self._active_type_id, self._active_type_id)}")
        if self._active_origin != "ALL":
            active_parts.append(f"来源：{ORIGIN_LABELS.get(self._active_origin, self._active_origin)}")
        if self._active_query.strip():
            active_parts.append(f"搜索：{self._active_query.strip()}")
        if active_parts and (self.isCategoriesCollapsed() or self._active_type_id == "ALL" or self._active_query.strip()):
            self.activeFilterLabel.setText("当前筛选：" + " · ".join(active_parts))
            self.activeFilterBar.show()
        else:
            self.activeFilterBar.hide()

        # Control list header
        type_label = self._type_label_map.get(self._active_type_id, self._active_type_id)
        self.listHeaderLabel.setText(f"{type_label} · {len(visible_ids)} 项")
        if self._active_origin != "ALL":
            self.listOriginHint.setText(ORIGIN_LABELS.get(self._active_origin, self._active_origin))
            self.listOriginHint.show()
        else:
            self.listOriginHint.hide()

        # Rebuild entryList ONLY when visible list order/contents changed
        new_ids = list(visible_ids)
        self._suppress_list_signal = True
        self.entryList.blockSignals(True)
        try:
            if new_ids != self._visible_ids:
                self._visible_ids = new_ids
                self.entryList.clear()
                target_row = -1
                for idx, iid in enumerate(new_ids):
                    item_data = by_id.get(iid)
                    if item_data is None:
                        continue
                    display = str(item_data.get("displayName") or item_data.get("title") or iid)
                    origin_code = str(item_data.get("origin", "custom"))
                    kind = str(item_data.get("kind", "control"))
                    is_comp = bool(item_data.get("isComposite", False)) or kind == "composite"
                    dep = str(item_data.get("extraDep", "") or "").strip()
                    summary = str(item_data.get("summary", "") or "")
                    origin_label = ORIGIN_LABELS.get(origin_code, "二开")
                    comp_suffix = "，组合页" if is_comp else ""

                    it = QListWidgetItem(display)
                    it.setData(ROLE_ITEM_ID, iid)
                    it.setData(ROLE_ENTRY_ID, str(item_data.get("entryId", iid)))
                    it.setData(ROLE_DISPLAY_NAME, display)
                    it.setData(ROLE_ORIGIN, origin_code)
                    it.setData(ROLE_KIND, kind)
                    it.setData(ROLE_IS_COMPOSITE, is_comp)
                    it.setData(ROLE_EXTRA_DEP, dep)
                    it.setData(ROLE_SUMMARY, summary)
                    it.setData(Qt.AccessibleTextRole, f"{display}，{origin_label}{comp_suffix}")
                    tip_lines = [f"{display} · {origin_label}"]
                    if summary:
                        tip_lines.append(summary)
                    if dep:
                        tip_lines.append(f"可选依赖：{dep}")
                    it.setToolTip("\n".join(tip_lines))
                    self.entryList.addItem(it)
                    if iid == self._active_item_id:
                        target_row = idx
                if target_row >= 0:
                    self.entryList.setCurrentRow(target_row)
                    self.entryList.scrollToItem(self.entryList.item(target_row))
                elif self._active_item_id == "":
                    self.entryList.setCurrentRow(-1)
            else:
                # Same visible list: just sync selection without tearing down rows
                cur_row = self.entryList.currentRow()
                target_row = -1
                if self._active_item_id:
                    for idx in range(self.entryList.count()):
                        if str(self.entryList.item(idx).data(ROLE_ITEM_ID)) == self._active_item_id:
                            target_row = idx
                            break
                if target_row != cur_row:
                    self.entryList.setCurrentRow(target_row)
                    if target_row >= 0:
                        self.entryList.scrollToItem(self.entryList.item(target_row))
        finally:
            self.entryList.blockSignals(False)
            self._suppress_list_signal = False

        # Empty indicator inside list
        is_empty = len(new_ids) == 0
        self.listEmptyLabel.setVisible(is_empty)
        self.entryList.setVisible(not is_empty)

    def _on_entry_current_changed(self, current: Optional[QListWidgetItem], _prev) -> None:
        if self._suppress_list_signal or current is None:
            return
        iid = str(current.data(ROLE_ITEM_ID) or "")
        if iid:
            self.itemChosen.emit(iid)

    def _on_entry_activated(self, item: Optional[QListWidgetItem]) -> None:
        if self._suppress_list_signal or item is None:
            return
        iid = str(item.data(ROLE_ITEM_ID) or "")
        if iid:
            self.itemChosen.emit(iid)

    def refreshTheme(self) -> None:
        if not isQtValid(self):
            return
        m = density_sidebar_metrics()
        self._root.setContentsMargins(m["panelMargin"], m["panelMargin"], m["panelMargin"], m["panelMargin"])
        self._root.setSpacing(m["sectionGap"])
        self.entryList.setMinimumHeight(m["rowHeight"] * 5 + 8)

        nav_spec = surface_spec(self, "nav", "normal")
        nav_hover_spec = surface_spec(self, "nav", "hover")
        card_spec = surface_spec(self, "card", "normal")

        alt = colorToQss(nav_spec.background)
        active_bar_bg = colorToQss(card_spec.background)
        hover_bg = colorToQss(nav_hover_spec.background)
        fg = colorToQss(nav_spec.foreground)
        sec = colorToQss(nav_spec.secondaryForeground)
        border = colorToQss(nav_spec.border)
        border_w = nav_spec.borderWidth
        accent = colorToQss(nav_spec.accent)
        radius = designMetric("controlRadius", self, 4)

        border_strong = colorToQss(
            nav_spec.border if nav_spec.highContrast else semanticColor(SemanticColor.BORDER_STRONG, widget=self)
        )
        self.setStyleSheet(
            f"#GallerySidebar {{ background-color: {alt}; border-right: {border_w}px solid {border}; }}"
            f"#GalleryCategorySection {{ background: transparent; }}"
            f"#GalleryListSection {{ background: transparent; border-top: {border_w}px solid {border}; }}"
            f"#GallerySectionCaption {{ color: {sec}; background: transparent; }}"
            f"#GalleryListHeader {{ color: {fg}; background: transparent; }}"
            f"#GalleryListOriginHint {{ color: {accent}; background: transparent; }}"
            f"#GalleryListEmptyLabel {{ color: {sec}; background: transparent; padding: 18px 8px; }}"
            f"#GalleryCategoryToggleBtn {{ color: {sec}; background: transparent; border: none; padding: 2px 6px; border-radius: {radius}px; }}"
            f"#GalleryCategoryToggleBtn:hover {{ color: {fg}; background-color: {hover_bg}; }}"
            f"#GalleryActiveFilterBar {{ background-color: {active_bar_bg}; border: {border_w}px solid {border}; border-radius: {radius}px; }}"
            f"#GallerySidebarSplitter::handle {{ background: transparent; }}"
            f"#GallerySidebarSplitter::handle:hover {{ background-color: {border}; border-radius: 2px; }}"
            f"#GalleryEntryList {{ background: transparent; border: none; outline: none; }}"
            f"#GallerySidebar QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; border: none; }}"
            f"#GallerySidebar QScrollBar::handle:vertical {{ background: {border_strong}; border-radius: 3px; min-height: 24px; }}"
            f"#GallerySidebar QScrollBar::handle:vertical:hover {{ background: {sec}; }}"
            f"#GallerySidebar QScrollBar::add-line:vertical, #GallerySidebar QScrollBar::sub-line:vertical {{ height: 0px; background: transparent; border: none; }}"
            f"#GallerySidebar QScrollBar::add-page:vertical, #GallerySidebar QScrollBar::sub-page:vertical {{ background: transparent; }}"
        )

        cf = getFont(m["badgeFontPx"] + 1)
        cf.setBold(True)
        self.categoryCaptionLabel.setFont(cf)
        self.listHeaderLabel.setFont(cf)
        self.listOriginHint.setFont(getFont(m["badgeFontPx"]))
        self.activeFilterLabel.setFont(getFont(m["badgeFontPx"]))
        self.activeFilterLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.listEmptyLabel.setFont(getFont(m["fontPx"]))

        self.categoryGrid.refreshTheme()
        self.entryList.refreshTheme()
        self.update()
