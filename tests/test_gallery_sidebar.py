# coding:utf-8
"""G3/G4 desktop navigation, sidebar, lifecycle, and compatibility tests."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from examples.liber_gallery import gallery_window as gallery_window_module
from examples.liber_gallery.catalog import ALL_ENTRIES, CATALOG
from examples.liber_gallery.gallery_navigation import BY_ID, ITEMS, TYPES
from examples.liber_gallery.gallery_selection import select_state
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery._sidebar_widgets import (
    ORIGIN_LABELS,
    ROLE_DISPLAY_NAME,
    ROLE_IS_COMPOSITE,
    ROLE_ITEM_ID,
    ROLE_ORIGIN,
)
from qfluentwidgets import (
    DensityMode,
    Theme,
    isDarkThemeMode,
    resetDesignTokens,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
)


def _flush(ms: int = 0) -> None:
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


class TestGallerySidebarAndWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setReducedMotion(False)
        _flush()

    def tearDown(self) -> None:
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setReducedMotion(False)
        _flush()

    def _make_window(self, **kwargs) -> LiberGalleryWindow:
        win = LiberGalleryWindow(**kwargs)
        win.show()
        _flush()
        return win

    def _close_window(self, win: LiberGalleryWindow) -> None:
        win.cleanup()
        win.close()
        win.deleteLater()
        _flush()

    def _type_pending_search(self, win: LiberGalleryWindow, text: str) -> None:
        win.searchEdit.setFocus()
        _flush()
        QTest.keyClicks(win.searchEdit, text)
        _flush()
        self.assertEqual(win.searchEdit.text(), text)
        self.assertTrue(win.sidebar._search_timer.isActive())

    # ------------------------------------------------------------------
    # A01 / A02: Functional categories & origin cross-filtering
    # ------------------------------------------------------------------
    def test_a01_functional_categories_and_no_origin_category(self) -> None:
        win = self._make_window()
        try:
            cats = win.categories()
            self.assertEqual(len(cats), 13)
            labels = {c["label"] for c in cats}
            for forbidden in ("官方控件", "增强控件", "二开控件"):
                self.assertNotIn(forbidden, labels)

            # Sidebar renders ALL + 13 functional category tiles
            tiles = win.sidebar.categoryGrid.tiles()
            self.assertEqual(len(tiles), 14)
            self.assertEqual(tiles[0].typeId(), "ALL")
            self.assertEqual(tiles[0].label(), "全部类别")

            # Visible items unique; deduplicated entryIds cover all 53 original demos
            vis_items = win.visibleItemIds()
            self.assertEqual(len(vis_items), len(set(vis_items)))
            self.assertEqual(len(vis_items), len(ITEMS))
            self.assertEqual(len(win.visibleEntryIds()), len(ALL_ENTRIES))

            # Persistent status clearly distinguishes control items vs demo pages
            status_text = win.statusBar.persistentMessage() if hasattr(win.statusBar, "persistentMessage") else ""
            if status_text:
                self.assertIn(str(len(ITEMS)), status_text)
                self.assertIn(str(len(ALL_ENTRIES)), status_text)
        finally:
            self._close_window(win)

    def test_a02_origin_and_type_cross_filtering_and_legacy_compat(self) -> None:
        win = self._make_window()
        try:
            expected_entries = {"official": 17, "enhanced": 5, "custom": 31}
            for origin, exp_count in expected_entries.items():
                win.setCategory("ALL")
                win.setOriginFilter(origin)
                _flush()
                self.assertEqual(len(win.visibleEntryIds()), exp_count)
                for iid in win.visibleItemIds():
                    self.assertEqual(BY_ID[iid]["origin"], origin)

            # Every (type, origin) combination matches select_state exactly
            win.setSearchText("")
            for t in TYPES[:5]:
                tid = t["id"]
                for origin in ("ALL", "official", "enhanced", "custom"):
                    win.setCategory(tid)
                    win.setOriginFilter(origin)
                    _flush()
                    st = select_state(type_id=tid, origin=origin, query="", current_id="", recent={})
                    self.assertEqual(win.visibleItemIds(), st["visible"])
                    tile = win.sidebar.categoryGrid.tileFor(tid)
                    self.assertIsNotNone(tile)
                    self.assertEqual(tile.count(), st["counts"].get(tid, 0))

            # Legacy compat: setCategory("official") -> ALL category + official origin
            win.setOriginFilter("ALL")
            win.setCategory("input")
            _flush()
            win.setCategory("official")
            _flush()
            self.assertEqual(win._active_type_id, "ALL")
            self.assertEqual(win._active_origin, "official")
            self.assertEqual(len(win.visibleEntryIds()), 17)
        finally:
            self._close_window(win)

    # ------------------------------------------------------------------
    # A03: Recent memory per category & origin stays within category
    # ------------------------------------------------------------------
    def test_a03_category_recent_memory_and_origin_stays_in_type(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            win.setCategory("input")
            _flush()
            self.assertTrue(win.selectItem("number-box"))
            _flush()
            self.assertEqual(win.activeItemId(), "number-box")

            # Switch origin inside input -> stays in input!
            win.setOriginFilter("official")
            _flush()
            self.assertEqual(win._active_type_id, "input")
            self.assertEqual(BY_ID[win.activeItemId()]["origin"], "official")
            self.assertEqual(BY_ID[win.activeItemId()]["typeId"], "input")

            # Switch back to ALL origin -> restores recent input choice (number-box) if visible
            win.setOriginFilter("ALL")
            _flush()
            self.assertEqual(win._active_type_id, "input")
            # Remember a choice in data, switch away and back -> restored
            win.setCategory("data")
            _flush()
            data_items = win.visibleItemIds()
            self.assertGreaterEqual(len(data_items), 2)
            pick_data = data_items[1]
            self.assertTrue(win.selectItem(pick_data))
            _flush()
            win.setCategory("layout")
            _flush()
            win.setCategory("data")
            _flush()
            self.assertEqual(win.activeItemId(), pick_data)
        finally:
            self._close_window(win)

    # ------------------------------------------------------------------
    # A04: Same-parent sub-item switching, signals, cache, property guard
    # ------------------------------------------------------------------
    def test_a04_subitem_switch_signals_and_no_recreate_on_reselect(self) -> None:
        # Find any parent entryId that has >= 2 split items in ITEMS
        by_parent: dict[str, list[str]] = {}
        for it in ITEMS:
            by_parent.setdefault(str(it["entryId"]), []).append(str(it["itemId"]))
        split_pair = next(((p, ids) for p, ids in by_parent.items() if len(ids) >= 2), None)
        if split_pair is None:
            self.skipTest("No split parent entries present in gallery_navigation.ITEMS")

        parent_eid, child_ids = split_pair
        id_a, id_b = child_ids[0], child_ids[1]

        win = self._make_window(initialEntryId=id_a, cacheMode="lru", maxCachedPages=2)
        try:
            item_events: list[str] = []
            entry_events: list[str] = []
            win.itemSelected.connect(item_events.append)
            win.entrySelected.connect(entry_events.append)

            self.assertEqual(win.activeItemId(), id_a)
            self.assertEqual(win.activeEntryId(), parent_eid)
            prev_a = win.currentPreview()
            created_before = win.lifecycleStats()["created"]

            # Re-selecting same itemId must NOT recreate or emit duplicate signals
            self.assertTrue(win.selectItem(id_a))
            _flush()
            self.assertIs(win.currentPreview(), prev_a)
            self.assertEqual(win.lifecycleStats()["created"], created_before)
            self.assertEqual(item_events, [])
            self.assertEqual(entry_events, [])

            # Switching to sibling sub-item emits itemSelected ONLY (not entrySelected!)
            self.assertTrue(win.selectItem(id_b))
            _flush()
            self.assertEqual(win.activeItemId(), id_b)
            self.assertEqual(win.activeEntryId(), parent_eid)
            self.assertEqual(item_events, [id_b])
            self.assertEqual(entry_events, [])
            self.assertEqual(win.entryTitleLabel.text(), BY_ID[id_b]["displayName"])
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), str(BY_ID[id_b]["code"]).rstrip("\n"))

            # Switching back reuses LRU cached instance keyed by itemId
            self.assertTrue(win.selectItem(id_a))
            _flush()
            self.assertIs(win.currentPreview(), prev_a)
            self.assertGreaterEqual(win.lifecycleStats()["reused"], 1)

            # Copy code matches active sub-item code
            copied = []
            win.codeCopied.connect(copied.append)
            txt = win.copyCurrentCode()
            self.assertEqual(txt.rstrip("\n"), str(BY_ID[id_a]["code"]).rstrip("\n"))
            self.assertEqual(len(copied), 1)
        finally:
            self._close_window(win)

    def test_a04_subitem_code_not_overwritten_by_parent_property_schema(self) -> None:
        # If number-box (or any schema entry) has a split sub-item, verify code stays sub-item's
        sub_of_nb = next(
            (str(it["itemId"]) for it in ITEMS if it["entryId"] == "number-box" and it["itemId"] != "number-box"),
            None,
        )
        win = self._make_window(initialEntryId="number-box")
        try:
            if sub_of_nb is None:
                # Even without a split sub-item, verify property panel binds by itemId cleanly
                self.assertEqual(win.propertyPanel._entry_id, "number-box")
                win.propertyPanel.setPropertyValue("value", 61.0)
                self.assertIn("value=61.0", win.codeView.toPlainText())
                return

            self.assertTrue(win.selectItem(sub_of_nb))
            _flush()
            expected_code = str(BY_ID[sub_of_nb]["code"]).rstrip("\n")
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), expected_code)
            self.assertIsNone(win.propertyPanel.currentSchema())
            # Guard rejects stale property code emissions
            win._on_property_code_updated("OVERWRITE_SENTINEL")
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), expected_code)
        finally:
            self._close_window(win)

    # ------------------------------------------------------------------
    # A05: Search, empty state recovery, and cleared stale details
    # ------------------------------------------------------------------
    def test_a05_empty_state_clears_details_and_offers_expand_scope(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            # Find a query that exists in another category but NOT in 'layout'
            target_item = next(it for it in ITEMS if it["typeId"] != "layout")
            query = str(target_item["displayName"])

            win.setCategory("layout")
            win.setSearchText(query)
            _flush()

            # Zero results inside layout -> right side cleared completely
            self.assertEqual(win.visibleItemIds(), [])
            self.assertEqual(win.activeItemId(), "")
            self.assertEqual(win.activeEntryId(), "")
            self.assertIs(win.previewStack.currentWidget(), win.emptySearchState)
            self.assertEqual(win.entryTitleLabel.text(), "")
            self.assertEqual(win.codeView.toPlainText(), "")
            self.assertEqual(win.metaView.toPlainText(), "")
            self.assertFalse(win.copyCodeBtn.isEnabled())
            self.assertTrue(win.categoryTag.isHidden())
            self.assertTrue(win.originTag.isHidden())
            self.assertTrue(win.depTag.isHidden())
            self.assertIsNone(win.propertyPanel.currentSchema())
            self.assertTrue(win.sidebar.listEmptyLabel.isVisible())

            # Expand to all categories keeps origin & query and reveals the match
            win.searchAllCategories()
            _flush()
            self.assertEqual(win._active_type_id, "ALL")
            self.assertIn(target_item["itemId"], win.visibleItemIds())
            self.assertTrue(win.copyCodeBtn.isEnabled())

            # Reset restores all filters
            win.setOriginFilter("official")
            win.setSearchText("no_match_zzz_12345")
            _flush()
            self.assertEqual(win.visibleItemIds(), [])
            win.resetFilters()
            _flush()
            self.assertEqual(win._active_type_id, "ALL")
            self.assertEqual(win._active_origin, "ALL")
            self.assertEqual(win._search_text, "")
            self.assertEqual(len(win.visibleItemIds()), len(ITEMS))
        finally:
            self._close_window(win)

    # ------------------------------------------------------------------
    # A06: Keyboard navigation, themes, densities, narrow responsive layout
    # ------------------------------------------------------------------
    def test_a06_keyboard_navigation_and_search_focus_preserved(self) -> None:
        win = self._make_window()
        try:
            # Ctrl+K focuses search
            win._focus_search()
            _flush()
            self.assertTrue(win.searchEdit.hasFocus() or win.searchEdit.isAncestorOf(QApplication.focusWidget()))

            # Arrow keys move focus across category tiles without losing navigation
            tiles = win.sidebar.categoryGrid.tiles()
            tiles[0].setFocus()
            _flush()
            QTest.keyClick(tiles[0], Qt.Key_Right)
            _flush()
            self.assertTrue(tiles[1].hasFocus())
            # Enter confirms category selection
            QTest.keyClick(tiles[1], Qt.Key_Return)
            _flush()
            self.assertEqual(win._active_type_id, tiles[1].typeId())

            # Esc clears active search
            win.setSearchText("Box")
            _flush()
            self.assertEqual(win.searchEdit.text(), "Box")
            win._handle_escape()
            _flush()
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")

            # List Return enters preview without recreating current instance
            cur_id = win.activeItemId()
            prev = win.currentPreview()
            created_before = win.lifecycleStats()["created"]
            win.sidebar.itemReturnPressed.emit(cur_id)
            _flush()
            self.assertIs(win.currentPreview(), prev)
            self.assertEqual(win.lifecycleStats()["created"], created_before)
        finally:
            self._close_window(win)

    def test_a06_themes_three_densities_and_narrow_adaptation(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            # Dark & Light toggle preserves selection
            win.themeCombo.setCurrentIndex(1)
            _flush()
            self.assertTrue(isDarkThemeMode())
            self.assertEqual(win.activeItemId(), "number-box")
            win.themeCombo.setCurrentIndex(0)
            _flush()
            self.assertFalse(isDarkThemeMode())

            # All three densities update tile & row metrics cleanly without losing state
            for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(mode)
                _flush()
                self.assertEqual(win.activeItemId(), "number-box")
                pm = win.grab()
                self.assertFalse(pm.isNull())

            # Narrow window auto-collapses detailTabs first, then sidebar behind nav toggle
            win.resize(880, 720)
            _flush()
            self.assertTrue(win.detailTabs.isHidden())
            self.assertFalse(win.navToggleBtn.isVisible())

            win.resize(640, 600)
            _flush()
            self.assertTrue(win.navToggleBtn.isVisible())
            self.assertTrue(win.sidebar.isHidden())
            win._toggle_narrow_nav()
            _flush()
            self.assertTrue(win.sidebar.isVisible())

            # Very short height auto-collapses category grid into compact toggle
            win.resize(1280, 440)
            _flush()
            self.assertTrue(win.sidebar.isVisible())
            self.assertTrue(win.sidebar.isCategoriesCollapsed())
            self.assertIn("▾", win.sidebar.categoryToggleBtn.text())

            # Restoring desktop size expands back cleanly
            win.resize(1280, 820)
            _flush()
            self.assertFalse(win.detailTabs.isHidden())
            self.assertFalse(win.sidebar.isCategoriesCollapsed())
        finally:
            self._close_window(win)

    def test_a07_debounced_user_typing_coalesces_updates(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            gen_before = win.entryGeneration()
            # Rapid consecutive edits inside searchEdit must debounce into a single state commit
            for text in ("x", "xy", "xyz", "no_match", "Number"):
                win.searchEdit.setText(text)
                win.searchEdit.textEdited.emit(text)
            _flush(30)
            # Before debounce interval completes, heavy rebuilds have NOT fired
            self.assertEqual(win._search_text, "")
            self.assertEqual(win.entryGeneration(), gen_before)

            # After debounce completes, only final query applies
            _flush(180)
            self.assertEqual(win._search_text, "Number")
            # Active number-box still matches -> zero preview recreations!
            self.assertEqual(win.entryGeneration(), gen_before)
        finally:
            self._close_window(win)

    def test_sidebar_rows_carry_source_and_composite_metadata(self) -> None:
        win = self._make_window()
        try:
            rows = {}
            for i in range(win.entryList.count()):
                it = win.entryList.item(i)
                iid = str(it.data(ROLE_ITEM_ID))
                self.assertIn(iid, BY_ID)
                origin = str(it.data(ROLE_ORIGIN))
                self.assertIn(origin, ORIGIN_LABELS)
                self.assertTrue(str(it.data(ROLE_DISPLAY_NAME)).strip())
                if BY_ID[iid].get("kind") == "composite" or BY_ID[iid].get("isComposite"):
                    self.assertTrue(bool(it.data(ROLE_IS_COMPOSITE)))
                rows[iid] = it

            # Composite rows use concise names; the separate "组合页" label is not duplicated.
            self.assertEqual(str(rows["file-manager-page"].data(ROLE_DISPLAY_NAME)), "文件管理页")
            self.assertEqual(str(rows["scene-viewer-page"].data(ROLE_DISPLAY_NAME)), "三维文件查看器")
            self.assertNotIn("按规划", rows["file-manager-page"].toolTip())
            self.assertIn("FluentDataGrid", rows["file-manager-page"].toolTip())
            self.assertIn("VispySceneView", rows["scene-viewer-page"].toolTip())

            # Default detail view reflects the concise title, composite kind, and cleaned summary.
            self.assertEqual(win.entryTitleLabel.text(), "文件管理页")
            self.assertEqual(win.breadcrumbItemLabel.text(), "文件管理页")
            self.assertEqual(win.kindTag.text(), "组合页")
            self.assertFalse(win.kindTag.isHidden())
            self.assertNotIn("按规划", win.entrySummaryLabel.text())
            self.assertIn("FluentDataGrid", win.entrySummaryLabel.text())
        finally:
            self._close_window(win)

    def test_select_entry_picks_first_visible_in_items_order_and_never_mutates_filter(self) -> None:
        win = self._make_window()
        try:
            win.setOriginFilter("official")
            _flush()
            # Custom item is hidden under official origin -> selectEntry returns False without changing filter
            self.assertFalse(win.selectEntry("number-box"))
            self.assertEqual(win._active_origin, "official")

            # Selecting a visible official entry returns True and picks first visible in ITEMS order
            win.setOriginFilter("ALL")
            _flush()
            for eid in ("official-text", "file-manager-page", "number-box"):
                expected = next(str(it["itemId"]) for it in ITEMS if it["entryId"] == eid)
                self.assertTrue(win.selectEntry(eid))
                _flush()
                self.assertEqual(win.activeItemId(), expected)
        finally:
            self._close_window(win)

    # ------------------------------------------------------------------
    # G3/G4 polish regressions: category toggle state, composite metadata,
    # pending debounce consistency, and _load_item synchronous reentrancy
    # ------------------------------------------------------------------
    def test_category_toggle_text_matches_expanded_first_layout_and_narrow_restore(self) -> None:
        win = LiberGalleryWindow(initialEntryId="number-box")
        sidebar = win.sidebar
        try:
            # Before show, Qt reports children hidden; the explicit expanded state must still win.
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")

            win.show()
            _flush()
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertTrue(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")
            self.assertEqual(sidebar.categoryToggleBtn.accessibleName(), "收起功能类别")

            # Manual collapse/expand updates state, grid visibility, and header text immediately.
            sidebar.categoryToggleBtn.click()
            _flush()
            self.assertTrue(sidebar.isCategoriesCollapsed())
            self.assertFalse(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "全部类别 ▾")
            self.assertIn("展开功能类别", sidebar.categoryToggleBtn.accessibleName())
            sidebar.categoryToggleBtn.click()
            _flush()
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertTrue(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")

            # Collapsed toggle shows the active category label; expanding restores 收起.
            win.setCategory("input")
            _flush()
            sidebar.setCategoriesCollapsed(True)
            _flush()
            self.assertEqual(sidebar.categoryToggleBtn.text(), "输入 ▾")
            sidebar.setCategoriesCollapsed(False)
            _flush()
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")
            win.setCategory("ALL")
            _flush()

            # Narrow mode hides the whole sidebar; that must not be mistaken for collapsed categories.
            win.resize(640, 600)
            _flush()
            self.assertTrue(sidebar.isHidden())
            self.assertFalse(sidebar.isCategoriesCollapsed())
            win.setCategory("data")
            _flush()
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")

            # Restoring desktop width shows the grid expanded with a synced toggle.
            win.resize(1280, 820)
            _flush()
            self.assertTrue(sidebar.isVisible())
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertTrue(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")
        finally:
            self._close_window(win)

    def test_category_auto_collapse_from_tight_height_restores_toggle_text(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        sidebar = win.sidebar
        try:
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")

            win.resize(1280, 440)
            _flush()
            self.assertTrue(sidebar.isCategoriesCollapsed())
            self.assertFalse(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "全部类别 ▾")

            win.resize(1280, 820)
            _flush()
            self.assertFalse(sidebar.isCategoriesCollapsed())
            self.assertTrue(sidebar.categoryGrid.isVisible())
            self.assertEqual(sidebar.categoryToggleBtn.text(), "收起 ▴")
        finally:
            self._close_window(win)

    def test_composite_pages_use_concise_names_without_breaking_search(self) -> None:
        data_entry = next(e for e in CATALOG if e["id"] == "file-manager-page")
        drawing_entry = next(e for e in CATALOG if e["id"] == "scene-viewer-page")
        fm = BY_ID["file-manager-page"]
        sv = BY_ID["scene-viewer-page"]

        # Concise names avoid duplicating the separate "组合页" kind label and parenthetical truncation.
        self.assertEqual(fm["displayName"], "文件管理页")
        self.assertEqual(sv["displayName"], "三维文件查看器")
        for name in (fm["displayName"], sv["displayName"]):
            self.assertNotIn("组合", name)
            self.assertNotIn("（", name)
        self.assertEqual(fm["kind"], "composite")
        self.assertEqual(sv["kind"], "composite")

        # Summaries drop development wording while keeping descriptive/searchable terms.
        self.assertNotIn("按规划", fm["summary"])
        self.assertNotIn("3.1", fm["summary"])
        self.assertNotIn("验证", fm["summary"])
        self.assertIn("FluentDataGrid", fm["summary"])
        self.assertNotIn("按规划", sv["summary"])
        self.assertIn("VispySceneView", sv["summary"])

        # Legacy catalog and parent title/alias compatibility stay intact.
        self.assertEqual(data_entry["title"], "数据管理页（文件管理组合）")
        self.assertEqual(drawing_entry["title"], "三维文件查看器（组合页）")
        self.assertEqual(fm["title"], data_entry["title"])
        self.assertEqual(sv["title"], drawing_entry["title"])
        for alias in ("文件管理页", "数据管理组合页", "数据管理页", "数据管理页（文件管理组合）"):
            self.assertIn(alias, fm["aliases"])
        for alias in ("三维文件查看器", "SceneViewerPage", "SceneView"):
            self.assertIn(alias, sv["aliases"])

        # Original keywords plus legacy display-name words still resolve both composite pages.
        for query in ("文件管理页", "数据管理页", "数据管理页（文件管理组合）", "数据管理组合页", "3.1", "文件管理 组合页"):
            st = select_state(type_id="ALL", origin="ALL", query=query, current_id="", recent={})
            self.assertIn("file-manager-page", st["visible"], query)
        for query in ("三维文件查看器", "三维文件查看器（组合页）", "SceneViewerPage", "SceneView", "组合页", "三维 查看器"):
            st = select_state(type_id="ALL", origin="ALL", query=query, current_id="", recent={})
            self.assertIn("scene-viewer-page", st["visible"], query)

    def test_pending_search_commits_consistently_on_category_and_origin_switch(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            self._type_pending_search(win, "Number")
            self.assertEqual(win._search_text, "")

            # Clicking a category tile applies the pending query immediately in one consistent commit.
            win.sidebar.categoryGrid.tileFor("input").click()
            _flush()
            expected = select_state(type_id="input", origin="ALL", query="Number", current_id="", recent={})["visible"]
            self.assertEqual(win._active_type_id, "input")
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win._search_text, "Number")
            self.assertEqual(win.visibleItemIds(), expected)
            self.assertFalse(win.sidebar._search_timer.isActive())
            version = win._selection_version
            _flush(200)
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win.visibleItemIds(), expected)
            self.assertEqual(win._selection_version, version)

            # Clicking the already-active category while another query is pending still filters now.
            win.setSearchText("")
            _flush()
            self._type_pending_search(win, "Number")
            self.assertEqual(win._search_text, "")
            win.sidebar.categoryGrid.tileFor("input").click()
            _flush()
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win._search_text, "Number")
            self.assertEqual(win.visibleItemIds(), expected)
            self.assertFalse(win.sidebar._search_timer.isActive())

            # Switching origin via the combo while pending filters within the current category.
            win.setSearchText("")
            win.setOriginFilter("ALL")
            _flush()
            self._type_pending_search(win, "Number")
            self.assertEqual(win._search_text, "")
            idx = next(i for i in range(win.originCombo.count()) if win.originCombo.itemData(i) == "official")
            win.originCombo.setCurrentIndex(idx)
            _flush()
            expected_off = select_state(type_id="input", origin="official", query="Number", current_id="", recent={})["visible"]
            self.assertEqual(win._active_type_id, "input")
            self.assertEqual(win._active_origin, "official")
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win._search_text, "Number")
            self.assertEqual(win.visibleItemIds(), expected_off)
            self.assertFalse(win.sidebar._search_timer.isActive())
            version = win._selection_version
            _flush(200)
            self.assertEqual(win.visibleItemIds(), expected_off)
            self.assertEqual(win._selection_version, version)

            # Programmatic filter calls follow the same pending-search contract.
            win.resetFilters()
            _flush()
            self._type_pending_search(win, "Number")
            win.setOriginFilter("enhanced")
            _flush()
            expected_enh = select_state(type_id="ALL", origin="enhanced", query="Number", current_id="", recent={})["visible"]
            self.assertEqual(win._active_origin, "enhanced")
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win._search_text, "Number")
            self.assertEqual(win.visibleItemIds(), expected_enh)
            self.assertFalse(win.sidebar._search_timer.isActive())
        finally:
            self._close_window(win)

    def test_pending_search_clears_without_late_writeback_on_escape_reset_and_item_click(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            all_ids = select_state(type_id="ALL", origin="ALL", query="", current_id="", recent={})["visible"]

            # Esc clears the pending text immediately and never lets it write back after the timer.
            self._type_pending_search(win, "Number")
            QTest.keyClick(win.searchEdit, Qt.Key_Escape)
            _flush()
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
            self.assertFalse(win.sidebar._search_timer.isActive())
            self.assertEqual(win.visibleItemIds(), all_ids)
            version = win._selection_version
            _flush(200)
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
            self.assertEqual(win.visibleItemIds(), all_ids)
            self.assertEqual(win._selection_version, version)

            # Reset button with a committed filter plus pending typing clears both immediately.
            win.setOriginFilter("official")
            _flush()
            self._type_pending_search(win, "Number")
            self.assertTrue(win.sidebar.resetBtn.isEnabled())
            win.sidebar.resetBtn.click()
            _flush()
            self.assertEqual(win._active_type_id, "ALL")
            self.assertEqual(win._active_origin, "ALL")
            self.assertEqual(win._search_text, "")
            self.assertEqual(win.searchEdit.text(), "")
            self.assertFalse(win.sidebar._search_timer.isActive())
            self.assertEqual(win.visibleItemIds(), all_ids)
            self.assertFalse(win.sidebar.resetBtn.isEnabled())
            version = win._selection_version
            _flush(200)
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
            self.assertEqual(win.visibleItemIds(), all_ids)
            self.assertEqual(win._selection_version, version)

            # Clicking a row while typing still commits the pending query without late write-back.
            win.setSearchText("")
            _flush()
            self._type_pending_search(win, "Number")
            current_row = win.sidebar.entryList.currentRow()
            target_row = 0 if current_row != 0 else 1
            win.sidebar.entryList.setCurrentRow(target_row)
            _flush()
            expected_number = select_state(type_id="ALL", origin="ALL", query="Number", current_id="", recent={})["visible"]
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win._search_text, "Number")
            self.assertEqual(win.visibleItemIds(), expected_number)
            self.assertFalse(win.sidebar._search_timer.isActive())
            version = win._selection_version
            _flush(200)
            self.assertEqual(win.searchEdit.text(), "Number")
            self.assertEqual(win.visibleItemIds(), expected_number)
            self.assertEqual(win._selection_version, version)
        finally:
            self._close_window(win)

    def test_load_item_reentrant_teardown_keeps_newer_selection(self) -> None:
        win = self._make_window(initialEntryId="number-box", cacheMode="none")
        try:
            item_events: list[str] = []
            entry_events: list[str] = []
            win.itemSelected.connect(item_events.append)
            win.entrySelected.connect(entry_events.append)
            old_preview = win.currentPreview()
            reentered: list[str] = []

            def _reenter_during_cleanup() -> None:
                if not reentered:
                    reentered.append("yes")
                    win.selectItem("path-picker")

            old_preview.cleanup = _reenter_during_cleanup
            win.selectItem("unit-spin-box")
            _flush()

            self.assertEqual(reentered, ["yes"])
            self.assertEqual(win.activeItemId(), "path-picker")
            self.assertEqual(win.activeEntryId(), "path-picker")
            self.assertEqual(win.entryTitleLabel.text(), BY_ID["path-picker"]["displayName"])
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), str(BY_ID["path-picker"]["code"]).rstrip("\n"))
            self.assertEqual(item_events, ["path-picker"])
            self.assertEqual(entry_events, ["path-picker"])
        finally:
            self._close_window(win)

    def test_load_item_reentrant_item_selected_slot_never_emits_stale_entry_selected(self) -> None:
        win = self._make_window(initialEntryId="path-picker")
        try:
            item_events: list[str] = []
            entry_events: list[str] = []
            win.itemSelected.connect(item_events.append)
            win.entrySelected.connect(entry_events.append)
            switched: list[str] = []

            def _switch_on_item_selected(item_id: str) -> None:
                if item_id == "number-box" and not switched:
                    switched.append(item_id)
                    win.selectItem("fluent-data-grid")

            win.itemSelected.connect(_switch_on_item_selected)
            win.selectItem("number-box")
            _flush()

            self.assertEqual(switched, ["number-box"])
            self.assertEqual(win.activeItemId(), "fluent-data-grid")
            self.assertEqual(win.activeEntryId(), "fluent-data-grid")
            self.assertEqual(win.entryTitleLabel.text(), BY_ID["fluent-data-grid"]["displayName"])
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), str(BY_ID["fluent-data-grid"]["code"]).rstrip("\n"))
            self.assertEqual(item_events, ["number-box", "fluent-data-grid"])
            self.assertEqual(entry_events, ["fluent-data-grid"])
        finally:
            self._close_window(win)

    def test_load_item_reentrant_same_parent_emits_entry_selected_once(self) -> None:
        by_parent: dict[str, list[str]] = {}
        for it in ITEMS:
            by_parent.setdefault(str(it["entryId"]), []).append(str(it["itemId"]))
        split_pair = next(
            ((p, ids) for p, ids in by_parent.items() if len(ids) >= 2 and p not in ("file-manager-page", "scene-viewer-page")),
            None,
        )
        if split_pair is None:
            self.skipTest("No lightweight split parent entries present")
        parent_eid, child_ids = split_pair
        id_a, id_b = child_ids[0], child_ids[1]

        win = self._make_window(initialEntryId="path-picker")
        try:
            item_events: list[str] = []
            entry_events: list[str] = []
            win.itemSelected.connect(item_events.append)
            win.entrySelected.connect(entry_events.append)
            switched: list[str] = []

            def _switch_sibling(item_id: str) -> None:
                if item_id == id_a and not switched:
                    switched.append(item_id)
                    win.selectItem(id_b)

            win.itemSelected.connect(_switch_sibling)
            win.selectItem(id_a)
            _flush()

            self.assertEqual(switched, [id_a])
            self.assertEqual(win.activeItemId(), id_b)
            self.assertEqual(win.activeEntryId(), parent_eid)
            self.assertEqual(win.entryTitleLabel.text(), BY_ID[id_b]["displayName"])
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), str(BY_ID[id_b]["code"]).rstrip("\n"))
            self.assertEqual(item_events, [id_a, id_b])
            self.assertEqual(entry_events, [parent_eid])
        finally:
            self._close_window(win)

    def test_load_item_reentrant_preview_creation_does_not_overwrite_newer_selection(self) -> None:
        win = self._make_window(initialEntryId="number-box")
        try:
            item_events: list[str] = []
            entry_events: list[str] = []
            win.itemSelected.connect(item_events.append)
            win.entrySelected.connect(entry_events.append)
            factory = gallery_window_module._create_item_preview
            reentered: list[str] = []

            def _create_with_reentry(item, parent):
                if item["itemId"] == "unit-spin-box" and not reentered:
                    reentered.append(item["itemId"])
                    win.selectItem("path-picker")
                return factory(item, parent)

            with mock.patch.object(gallery_window_module, "_create_item_preview", side_effect=_create_with_reentry):
                win.selectItem("unit-spin-box")
            _flush()

            self.assertEqual(reentered, ["unit-spin-box"])
            self.assertEqual(win.activeItemId(), "path-picker")
            self.assertEqual(win.activeEntryId(), "path-picker")
            self.assertEqual(win.entryTitleLabel.text(), BY_ID["path-picker"]["displayName"])
            self.assertEqual(win.codeView.toPlainText().rstrip("\n"), str(BY_ID["path-picker"]["code"]).rstrip("\n"))
            self.assertEqual(item_events, ["path-picker"])
            self.assertEqual(entry_events, ["path-picker"])
            self.assertIsNotNone(win.currentPreview())
            self.assertIs(win.previewStack.currentWidget(), win.previewHolder)
        finally:
            self._close_window(win)

    def test_load_item_reentrant_slot_to_empty_state_skips_stale_entry_selected(self) -> None:
        win = self._make_window(initialEntryId="path-picker")
        try:
            entry_events: list[str] = []
            win.entrySelected.connect(entry_events.append)
            switched: list[str] = []

            def _clear_search_on_item_selected(item_id: str) -> None:
                if item_id == "number-box" and not switched:
                    switched.append(item_id)
                    win.setSearchText("no_match_zzz_12345")

            win.itemSelected.connect(_clear_search_on_item_selected)
            win.selectItem("number-box")
            _flush()

            self.assertEqual(switched, ["number-box"])
            self.assertEqual(win.activeItemId(), "")
            self.assertEqual(win.activeEntryId(), "")
            self.assertIs(win.previewStack.currentWidget(), win.emptySearchState)
            self.assertEqual(win.visibleItemIds(), [])
            self.assertEqual(win.searchEdit.text(), "no_match_zzz_12345")
            self.assertEqual(entry_events, [])
        finally:
            self._close_window(win)

    def test_load_item_reentrant_cleanup_in_item_selected_emits_no_stale_entry_selected(self) -> None:
        win = self._make_window(initialEntryId="path-picker")
        try:
            entry_events: list[str] = []
            win.entrySelected.connect(entry_events.append)
            cleaned: list[str] = []

            def _cleanup_on_item_selected(item_id: str) -> None:
                if item_id == "number-box" and not cleaned:
                    cleaned.append(item_id)
                    win.cleanup()

            win.itemSelected.connect(_cleanup_on_item_selected)
            win.selectItem("number-box")
            _flush()

            self.assertEqual(cleaned, ["number-box"])
            self.assertTrue(win._cleaned)
            self.assertIsNone(win.currentPreview())
            self.assertEqual(entry_events, [])
        finally:
            self._close_window(win)


if __name__ == "__main__":
    unittest.main()
