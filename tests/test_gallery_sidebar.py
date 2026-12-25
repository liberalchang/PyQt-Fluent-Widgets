# coding:utf-8
"""G3/G4 desktop navigation, sidebar, lifecycle, and compatibility tests."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from examples.liber_gallery.catalog import ALL_ENTRIES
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
            for i in range(win.entryList.count()):
                it = win.entryList.item(i)
                iid = str(it.data(ROLE_ITEM_ID))
                self.assertIn(iid, BY_ID)
                origin = str(it.data(ROLE_ORIGIN))
                self.assertIn(origin, ORIGIN_LABELS)
                self.assertTrue(str(it.data(ROLE_DISPLAY_NAME)).strip())
                if BY_ID[iid].get("kind") == "composite" or BY_ID[iid].get("isComposite"):
                    self.assertTrue(bool(it.data(ROLE_IS_COMPOSITE)))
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


if __name__ == "__main__":
    unittest.main()
