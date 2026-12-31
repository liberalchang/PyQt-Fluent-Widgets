# coding:utf-8
"""M9 offscreen regression tests covering:
- Unified Liber Gallery (categories, search, keyboard, live params, copy, fallback, cleanup)
- Plan 3.1 FileManagerPage composite page (search, filter, sort, multi-select, pagination, create, display opts, StateView)
- ScenePropertyPanel / ScenePropertyBinder (sync, metadata, edit write-back, bounds update, remove/clear, destroyed, degraded)
- Docs metadata single source of truth, sync script idempotency, generated JS & screenshots, asset-dims consistency
- No-NumPy / no-Vispy base import safety & top-level exports
"""

import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import fluentkit as q
from fluentkit import (
    ColorMode,
    DensityMode,
    LayerTransform,
    ReadOptions,
    ScenePropertyBinder,
    ScenePropertyPanel,
    Theme,
    ViewState,
    VispySceneView,
    density,
    isDarkThemeMode,
    isReducedMotion,
    read_asset,
    resetDesignTokens,
    semanticColor,
    SemanticColor,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
)
from examples.liber_gallery.catalog import (
    ALL_CATEGORIES,
    ALL_ENTRIES,
    CATALOG,
    CATEGORIES,
    OFFICIAL_DEMOS,
    get_catalog_entry,
)
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.pages.file_manager_page import FileManagerPage
from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage
from examples.liber_gallery.previews import create_preview_widget
from examples.vispy.m7_scene_viewer_demo import M7SceneViewerDemo, generate_synthetic_samples
from scripts import sync_liber_docs


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _png_size(path: Path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Not PNG: {path}"
    return struct.unpack(">II", data[16:24])


class TestM9DocGaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setReducedMotion(False)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setReducedMotion(False)
        _flush()

    # ------------------------------------------------------------------
    # 1. Unified Gallery tests
    # ------------------------------------------------------------------
    def test_gallery_categories_and_required_entries(self):
        expected_cats = {"输入", "数据", "导航", "命令", "窗口", "布局", "反馈", "图标", "绘图", "图表", "AI"}
        actual_cats = {c["label"] for c in CATEGORIES}
        self.assertEqual(actual_cats, expected_cats)

        # Every category must have at least one runnable catalog entry
        for cat in CATEGORIES:
            items = [e for e in CATALOG if e["categoryId"] == cat["id"]]
            self.assertGreaterEqual(len(items), 1, f"Category {cat['id']} is empty")

        # Priority controls, composite pages & newly added coverage entries present
        ids = {e["id"] for e in CATALOG}
        for req in (
            "sortable-table",
            "command-bar",
            "top-navigation-bar",
            "file-manager-page",
            "scene-viewer-page",
            "scene-property-panel",
            "scene-overlays-measure",
            "echarts-chart",
            "assistant-panel",
            "ai-cards-diff",
            "extra-icons",
            "enhanced-inputs",
            "color-pickers",
            "top-navigation-window",
            "menu-bar",
            "command-bar-variants",
            "tool-panel",
            "drawer-window",
            "hybrid-window",
            "fluent-splitter",
            "vispy-2d-3d-drawing",
            "chat-streaming-web",
            "chat-native",
        ):
            self.assertIn(req, ids)

    def test_gallery_smoke_all_entries_and_no_fallback_error(self):
        win = LiberGalleryWindow()
        win.show()
        _flush()
        try:
            for entry in CATALOG:
                eid = str(entry["id"])
                self.assertTrue(win.selectEntry(eid), f"Failed selecting {eid}")
                _flush()
                preview = win.currentPreview()
                self.assertIsNotNone(preview)
                self.assertEqual(win.activeEntryId(), eid)
                # Ensure no preview crashed into generic error fallback
                texts = [lb.text() for lb in preview.findChildren(type(win.brandLabel))]
                self.assertNotIn("预览加载失败", texts, f"{eid} hit error fallback: {texts}")
                self.assertNotIn("未注册预览", texts, f"{eid} unregistered")
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_search_keyboard_copy_and_live_params(self):
        win = LiberGalleryWindow(initialEntryId="top-navigation-bar")
        win.show()
        _flush()
        try:
            # TopNavigationBar light mode preview check (default card elsewhere untouched)
            preview = win.currentPreview()
            self.assertEqual(preview.topNavBar.itemStyle(), "light")
            preview.widthSlider.setValue(500)
            _flush()
            self.assertFalse(preview.topNavBar.isTextVisible())
            preview.widthSlider.setValue(850)
            _flush()
            self.assertTrue(preview.topNavBar.isTextVisible())

            # Search & empty search state
            win.setSearchText("no_such_widget_xyz")
            _flush()
            self.assertEqual(win.visibleEntryIds(), [])
            self.assertIs(win.previewStack.currentWidget(), win.emptySearchState)

            win.setSearchText("Property")
            _flush()
            visible = win.visibleEntryIds()
            self.assertIn("property-grid", visible)
            self.assertIn("scene-property-panel", visible)

            # Keyboard switching in entryList
            win.setSearchText("")
            win.setCategory("data")
            _flush()
            win.entryList.setCurrentRow(0)
            rows = win.visibleItemIds()
            self.assertEqual(win.activeItemId(), rows[0])
            first_id = win.activeEntryId()
            QTest.keyClick(win.entryList, Qt.Key_Down)
            _flush()
            self.assertEqual(win.activeItemId(), rows[1])
            # Adjacent controls can belong to the same Gallery entry. Also
            # exercise a keyboard transition across the first parent boundary.
            boundary = next(i for i, row in enumerate(rows) if row.split("/", 1)[0] != first_id)
            win.entryList.setCurrentRow(boundary - 1)
            QTest.keyClick(win.entryList, Qt.Key_Down)
            _flush()
            self.assertEqual(win.activeItemId(), rows[boundary])
            self.assertNotEqual(win.activeEntryId(), first_id)

            # Copy code updates clipboard and emits signal
            copied = []
            win.codeCopied.connect(copied.append)
            code = win.copyCurrentCode()
            self.assertTrue(bool(code.strip()))
            self.assertEqual(copied, [code])

            # Live parameters actually mutate global design tokens
            win.themeCombo.setCurrentIndex(1)  # Dark
            _flush()
            self.assertTrue(isDarkThemeMode())

            # External theme switch syncs themeCombo so user can switch back to Light
            setTheme(Theme.LIGHT)
            _flush()
            self.assertEqual(win.themeCombo.itemData(win.themeCombo.currentIndex()), Theme.LIGHT)
            setTheme(Theme.DARK)
            _flush()
            self.assertEqual(win.themeCombo.itemData(win.themeCombo.currentIndex()), Theme.DARK)
            # Switching back via themeCombo index 0 works
            win.themeCombo.setCurrentIndex(0)
            _flush()
            self.assertFalse(isDarkThemeMode())

            # Dark theme detailTabs has dark stylesheet rules (no default white pane border)
            setTheme(Theme.DARK)
            _flush()
            qss = win.styleSheet()
            self.assertIn("#GalleryDetailTabs::pane", qss)
            self.assertIn("#GalleryDetailTabs > QTabBar::tab:selected", qss)
            win_img = win.grab().toImage()
            tab_pos = win.detailTabs.mapTo(win, win.detailTabs.rect().topLeft())
            tw, th = win.detailTabs.width(), win.detailTabs.height()
            self.assertLess(win_img.pixelColor(tab_pos.x() + tw // 2, tab_pos.y() + 2).lightness(), 100)
            self.assertLess(win_img.pixelColor(tab_pos.x() + 2, tab_pos.y() + th // 2).lightness(), 100)
            # Sample the code editor's text-free bottom padding instead of the pane centre:
            # the centre can land on white code glyphs now that detailTabs hosts the code view.
            code_pos = win.codeView.mapTo(win, win.codeView.rect().topLeft())
            cw, ch = win.codeView.width(), win.codeView.height()
            self.assertLess(win_img.pixelColor(code_pos.x() + cw // 2, code_pos.y() + ch - 4).lightness(), 100)
            setTheme(Theme.LIGHT)
            _flush()

            win.accentCombo.setCurrentIndex(2)  # #d83b01
            _flush()
            self.assertEqual(q.qconfig.themeColor.value.name().lower(), "#d83b01")
            self.assertEqual(
                semanticColor(SemanticColor.ACCENT, Theme.LIGHT).name().lower(),
                "#d83b01",
            )
            self.assertNotEqual(
                semanticColor(SemanticColor.ACCENT, Theme.DARK).name().lower(),
                "#009faa",
            )

            win.densityCombo.setCurrentIndex(0)  # Compact
            _flush()
            self.assertEqual(density(), DensityMode.COMPACT)

            # External density / reducedMotion sync
            setDensity(DensityMode.COMFORTABLE)
            setReducedMotion(True)
            win._sync_param_controls()
            _flush()
            self.assertEqual(win.densityCombo.itemData(win.densityCombo.currentIndex()), DensityMode.COMFORTABLE)
            self.assertTrue(win.reducedMotionSwitch.isChecked())

            # Missing preview factory degrades gracefully
            fallback = create_preview_widget("nonexistent_factory_key")
            self.assertIsNotNone(fallback)
            fallback.deleteLater()
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_unified_gallery_includes_official_and_forwarding(self):
        """Verify unified Gallery merges 17 official (12 upstream + 5 supplemental) + 36 enhanced/custom demos."""
        from unittest import mock
        from examples.gallery import demo as legacy_demo
        from examples.gallery.app.view.gallery_interface import GalleryInterface
        from examples.liber_gallery.official_loader import official_logo_icon

        self.assertEqual(len(OFFICIAL_DEMOS), 17)
        self.assertEqual(len(CATALOG), 36)
        self.assertEqual(len(ALL_ENTRIES), 53)
        self.assertEqual(len(ALL_CATEGORIES), 12)  # official + 11 liber categories

        win = LiberGalleryWindow()
        win.show()
        _flush()
        try:
            self.assertFalse(official_logo_icon().isNull())
            self.assertEqual(len(win.visibleEntryIds()), 53)

            # Source filter isolates official / enhanced / custom cleanly
            win.setOriginFilter("official")
            _flush()
            self.assertEqual(len(win.visibleEntryIds()), 17)
            embedded_12 = {
                "official-basic-input", "official-date-time", "official-dialogs", "official-icons",
                "official-layout", "official-material", "official-menus", "official-navigation",
                "official-scroll", "official-status-info", "official-text", "official-view",
            }
            for entry in OFFICIAL_DEMOS:
                eid = str(entry["id"])
                self.assertTrue(win.selectEntry(eid), f"Failed selecting official demo {eid}")
                _flush()
                preview = win.currentPreview()
                if eid in embedded_12:
                    self.assertIsInstance(preview, GalleryInterface, f"{eid} is not a GalleryInterface")
                texts = [lb.text() for lb in preview.findChildren(type(win.brandLabel))]
                self.assertNotIn("预览加载失败", texts, f"{eid} hit error fallback")

            win.setOriginFilter("enhanced")
            _flush()
            enh_ids = win.visibleEntryIds()
            self.assertGreater(len(enh_ids), 0)
            self.assertTrue(all(e["origin"] == "enhanced" for e in CATALOG if e["id"] in enh_ids))

            win.setOriginFilter("custom")
            _flush()
            cus_ids = win.visibleEntryIds()
            self.assertGreater(len(cus_ids), 0)
            self.assertEqual(len(enh_ids) + len(cus_ids), 36)

            # Search covers official demos too
            win.setOriginFilter("ALL")
            win.setSearchText("AcrylicLabel")
            _flush()
            self.assertIn("official-material", win.visibleEntryIds())
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

        # Legacy examples/gallery/demo.py forwards to unified Gallery by default
        with mock.patch("examples.liber_gallery.main.main", return_value=0) as mocked_main:
            rc = legacy_demo.main([])
            self.assertEqual(rc, 0)
            mocked_main.assert_called_once()

    def test_breadcrumb_positive_font_pixel_size_and_label_getter(self):
        """Regression: getFont() uses pointSizeF (pixelSize()==-1); BreadcrumbBar & Label must stay positive."""
        from fluentkit import BodyLabel, BreadcrumbBar
        from fluentkit.common.font import fontPixelSize, getFont

        f = getFont(14)
        self.assertEqual(f.pixelSize(), -1)
        self.assertGreater(fontPixelSize(f), 0)

        bar = BreadcrumbBar()
        bar.setFont(f)
        self.assertGreater(bar.elideButton.width(), 0)
        self.assertGreater(bar.elideButton.height(), 0)
        bar.addItem("root", "首页")
        bar.addItem("sub", "子目录")
        bar.addItem("leaf", "当前文件")
        bar.resize(400, 36)
        bar.show()
        _flush()
        for item in bar.items:
            self.assertGreater(item.width(), 0)
            self.assertGreater(item.height(), 10)
        pm = bar.grab()
        self.assertFalse(pm.isNull())
        bar.close()
        bar.deleteLater()

        lbl = BodyLabel("测试")
        lbl.setFont(f)
        self.assertGreater(lbl.pixelFontSize, 0)
        lbl.deleteLater()
        _flush()

    def test_scene_overlays_measure_layout_and_extra_icons(self):
        """Verify redesigned scene-overlays-measure 2-col layout & extra-icons browser."""
        # 1. scene-overlays-measure
        ov = create_preview_widget("scene_overlays_measure")
        ov.resize(1100, 650)
        ov.show()
        _flush()
        try:
            self.assertTrue(hasattr(ov, "splitter"))
            self.assertTrue(hasattr(ov, "sceneView"))
            self.assertTrue(hasattr(ov, "layerPanel"))
            self.assertGreaterEqual(len(ov.sceneView.layers()), 1)
            self.assertGreaterEqual(ov.layerPanel.width(), 200)
            self.assertGreaterEqual(ov.sceneView.width(), 200)
            self.assertIn("5.000", ov.summaryLabel.text())
        finally:
            ov.cleanup()
            ov.close()
            ov.deleteLater()
            _flush()

        # 2. extra-icons browser
        icw = create_preview_widget("extra_icons")
        icw.resize(1000, 620)
        icw.show()
        _flush()
        try:
            self.assertEqual(icw.antCount, 600)
            self.assertEqual(icw.drawCount, 9)
            self.assertEqual(icw.fluentCount, 174)
            icw.searchEdit.setText("HOME")
            _flush()
            self.assertGreater(icw.iconGrid.count(), 0)
            # Switch to DrawIcon library -> shows all 9
            icw.libCombo.setCurrentIndex(1)
            icw.searchEdit.setText("")
            _flush()
            self.assertEqual(icw.iconGrid.count(), 9)
        finally:
            icw.close()
            icw.deleteLater()
            _flush()

    def test_round2_gallery_blocker_regressions(self):
        """Regression tests for ToolPanel buttons, StreamingChatView info height, and official supplement."""
        # 1. ToolPanel: VerticalToolPanel + 4 Views must all be populated & visible with non-zero height
        tp = create_preview_widget("tool_panel")
        tp.resize(1100, 620)
        tp.show()
        _flush()
        try:
            for attr in ("verticalToolPanel", "verticalToolPanelView", "horizontalToolPanelView", "scrollableToolPanelView", "responsiveToolPanelView"):
                panel = getattr(tp, attr)
                btns = panel.toolButtons() if callable(panel.toolButtons) else panel.toolButtons
                self.assertGreaterEqual(len(btns), 5, f"{attr} has fewer than 5 tool buttons")
                self.assertGreater(panel.height(), 30, f"{attr} collapsed to {panel.height()}px")
        finally:
            tp.close()
            tp.deleteLater()
            _flush()

        # 2. StreamingChatView: info label must NOT expand to fill preview before mount
        sc = create_preview_widget("chat_streaming_web")
        sc.resize(1080, 620)
        sc.show()
        _flush()
        try:
            if hasattr(sc, "_info_label"):
                self.assertLess(sc._info_label.height(), 100, f"info label too tall: {sc._info_label.height()}")
                self.assertGreater(sc._stage.height(), 250)
        finally:
            if hasattr(sc, "cleanup"):
                sc.cleanup()
            sc.close()
            sc.deleteLater()
            _flush()

        # 3. official-supplement builds all 4 tabs cleanly
        osup = create_preview_widget("official_supplement")
        osup.resize(1000, 600)
        osup.show()
        _flush()
        try:
            self.assertEqual(osup.tabs.count(), 4)
        finally:
            osup.close()
            osup.deleteLater()
            _flush()

        # 4. FluentHybridWindow init must not fail with missing 'bridge' on early resizeEvent
        from fluentkit.hybrid import FluentHybridWindow, resource_qml  # noqa: F401
        hw = FluentHybridWindow()
        try:
            self.assertIsNotNone(hw.bridge)
        finally:
            hw.close()
            hw.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 2. Plan 3.1 FileManagerPage tests
    # ------------------------------------------------------------------
    def test_file_manager_page_interactions(self):
        page = FileManagerPage(totalItems=128, pageSize=20)
        page.show()
        _flush()
        try:
            self.assertEqual(page.totalRecordCount(), 128)
            self.assertEqual(page.countLabel.text(), "128 项")
            self.assertEqual(page.pageInfoLabel.text(), "1–20 / 128")
            self.assertEqual(page.selectedLabel.text(), "已选 0 项")
            self.assertFalse(page.prevPageBtn.isEnabled())
            self.assertTrue(page.nextPageBtn.isEnabled())

            # Pagination next/prev & cross-page multi-select
            first_row_id = page.grid.sourceModel().rowIdAt(0)
            page.grid.setRowChecked(first_row_id, True)
            _flush()
            self.assertEqual(page.selectedLabel.text(), "已选 1 项")

            page.nextPage()
            _flush()
            self.assertEqual(page.currentPage(), 2)
            self.assertEqual(page.pageInfoLabel.text(), "21–40 / 128")
            self.assertTrue(page.prevPageBtn.isEnabled())
            # Selection preserved across pages
            self.assertEqual(page.checkedIds(), [first_row_id])
            self.assertEqual(page.selectedLabel.text(), "已选 1 项")

            page.prevPage()
            _flush()
            self.assertEqual(page.currentPage(), 1)
            self.assertIn(first_row_id, page.grid.checkedRowIds())

            # Create new record updates total count & page 1
            created = page.createRecord("new_scan.pcd", "点云", size_kb=512.0)
            _flush()
            self.assertEqual(page.totalRecordCount(), 129)
            self.assertEqual(page.countLabel.text(), "129 项")
            self.assertEqual(page.grid.sourceModel().rowIdAt(0), created["id"])

            # Search & type filter
            page.setSearchText("new_scan")
            _flush()
            self.assertEqual(page.filteredRecordCount(), 1)
            self.assertEqual(page.pageInfoLabel.text(), "1–1 / 1")

            page.resetFilters()
            _flush()
            self.assertEqual(page.filteredRecordCount(), 129)

            page.setTypeFilter("文件夹")
            _flush()
            self.assertGreater(page.filteredRecordCount(), 0)
            self.assertLess(page.filteredRecordCount(), 129)
            page.resetFilters()
            _flush()

            # Sorting via sortChanged updates global slice
            page.grid.sortChanged.emit("name", Qt.DescendingOrder)
            _flush()
            first_name = page.grid.sourceModel().recordAt(0)["name"]
            page.grid.sortChanged.emit("name", Qt.AscendingOrder)
            _flush()
            asc_first_name = page.grid.sourceModel().recordAt(0)["name"]
            self.assertNotEqual(first_name, asc_first_name)

            # Row height / alternating / grid lines options persist across density change
            page.setGridRowHeight(44)
            setDensity(DensityMode.COMPACT)
            _flush()
            self.assertEqual(page.grid.rowHeight(), 44)
            page.altRowCheck.setChecked(False)
            page.hGridCheck.setChecked(False)
            page.vGridCheck.setChecked(True)
            _flush()
            self.assertFalse(page.grid.alternatingRowColors())
            self.assertFalse(page.grid.showHorizontalGridLines())
            self.assertTrue(page.grid.showVerticalGridLines())

            # Column config toggle
            page.grid.setColumnVisible("owner", True)
            self.assertTrue(page.grid.columnConfig()["owner"])

            # StateView switching (empty / loading / error + retry)
            page.setViewMode(ViewState.EMPTY)
            _flush()
            self.assertEqual(page.stateView.state(), ViewState.EMPTY)
            page.setViewMode(ViewState.LOADING)
            _flush()
            self.assertEqual(page.stateView.state(), ViewState.LOADING)
            page.setViewMode(ViewState.ERROR)
            _flush()
            self.assertEqual(page.stateView.state(), ViewState.ERROR)
            # Click actual retry button inside ERROR EmptyState
            from PySide6.QtWidgets import QPushButton
            retry_btn = next(
                b for b in page.stateView.findChildren(QPushButton)
                if b.isVisible() and "重试" in b.text()
            )
            retry_btn.click()
            _flush()
            self.assertEqual(page.stateView.state(), ViewState.CONTENT)
            page.stateView.retryRequested.emit() if False else None
            # StateView retry button tested above; also verify yearless mtime edit + sort/page/create/delete
            rid_date = page.grid.sourceModel().rowIdAt(0)
            self.assertTrue(page.grid.updateRecord(rid_date, {"mtime": "12-25 10:00"})[0])
            edited_mtime = page.grid.sourceModel().recordAt(0)["mtime"]
            self.assertGreaterEqual(edited_mtime.year, 2000)
            page.grid.sortBy("mtime", Qt.AscendingOrder)
            _flush()
            page.grid.sortBy("mtime", Qt.DescendingOrder)
            _flush()
            page.nextPage()
            _flush()
            self.assertEqual(page.currentPage(), 2)
            created2 = page.createRecord("after_mtime_edit.pcd", "点云", size_kb=2.0)
            _flush()
            before_del = page.totalRecordCount()
            before_checked = len(page.checkedIds())
            page.grid.setRowChecked(created2["id"], True)
            _flush()
            self.assertEqual(page.deleteCheckedRecords(), before_checked + 1)
            self.assertEqual(page.totalRecordCount(), before_del - (before_checked + 1))
            # Pre-1970 datetime sorting safety on Windows
            from datetime import datetime as _dt
            page._all_records[0]["mtime"] = _dt(1900, 12, 25, 10, 0)
            page.grid.sortChanged.emit("mtime", Qt.AscendingOrder)
            _flush()
            page.nextPage()
            _flush()
            self.assertEqual(page.currentPage(), 2)
        finally:
            page.close()
            page.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 3. ScenePropertyPanel / ScenePropertyBinder tests
    # ------------------------------------------------------------------
    def test_scene_property_panel_sync_edit_and_lifecycle(self):
        self.assertIs(q.ScenePropertyPanel, ScenePropertyPanel)
        self.assertIs(q.ScenePropertyBinder, ScenePropertyBinder)

        with tempfile.TemporaryDirectory(prefix="qfw_m9_prop_") as tmp:
            samples = generate_synthetic_samples(Path(tmp))
            scene = VispySceneView()
            panel = ScenePropertyPanel(scene)
            panel.show()
            _flush()

            try:
                # Initially empty
                self.assertEqual(panel.activeLayerId(), "")
                self.assertIs(panel._stack.currentWidget(), panel.emptyState)

                # Add PCD & STL assets
                pcd_id = scene.add_asset(read_asset(samples["pcd"], ReadOptions(sample_step=1)))
                stl_id = scene.add_asset(read_asset(samples["stl"]))
                _flush()

                # Auto-selects first layer and displays metadata
                self.assertEqual(panel.activeLayerId(), pcd_id)
                self.assertIs(panel._stack.currentWidget(), panel.propertyGrid)
                self.assertEqual(panel.propertyGrid.value("asset_format"), "PCD")
                self.assertEqual(panel.propertyGrid.value("layer_id"), pcd_id)
                self.assertEqual(panel.propertyGrid.value("source_up"), scene.get_layer(pcd_id).source_up)
                self.assertEqual(panel.propertyGrid.value("target_up"), scene.get_layer(pcd_id).target_up)
                old_bounds_str = panel.propertyGrid.value("world_bounds")
                self.assertNotEqual(old_bounds_str, "—")

                # Edit visibility -> reflected in scene
                panel.propertyGrid.setValue("visible", False)
                _flush()
                self.assertFalse(scene.get_layer(pcd_id).visible)

                # Edit point_size & solid_color -> reflected in scene
                panel.propertyGrid.setValue("point_size", 7.5)
                _flush()
                self.assertAlmostEqual(scene.get_layer(pcd_id).point_size, 7.5, places=3)

                panel.propertyGrid.setValue("solid_color", "#ff5500")
                _flush()
                info = scene.get_layer(pcd_id)
                self.assertEqual(info.color_mode, ColorMode.SOLID)
                self.assertAlmostEqual(info.solid_color[0], 1.0, places=2)
                self.assertAlmostEqual(info.solid_color[1], 0x55 / 255.0, places=2)

                # Edit invalid color -> rejected, restored to previous valid hex
                panel.propertyGrid.setValue("solid_color", "not-a-color")
                _flush()
                self.assertEqual(panel.propertyGrid.value("solid_color"), "#ff5500")

                # Edit position & scale -> updates world bounds & size
                panel.propertyGrid.setValue("pos_x", 5.0)
                panel.propertyGrid.setValue("scale_z", 2.0)
                _flush()
                updated = scene.get_layer(pcd_id)
                self.assertAlmostEqual(updated.transform.position[0], 5.0, places=3)
                self.assertAlmostEqual(updated.transform.scale[2], 2.0, places=3)
                self.assertNotEqual(panel.propertyGrid.value("world_bounds"), old_bounds_str)

                # Reset material & reset transform
                self.assertTrue(panel.resetMaterial())
                self.assertTrue(panel.resetTransform())
                _flush()
                reset_info = scene.get_layer(pcd_id)
                self.assertEqual(reset_info.color_mode, ColorMode.ORIGINAL)
                self.assertAlmostEqual(reset_info.transform.position[0], 0.0, places=3)

                # Switch selected layer to STL (point_size hidden for mesh)
                scene.select_layer(stl_id)
                _flush()
                self.assertEqual(panel.activeLayerId(), stl_id)
                self.assertEqual(panel.propertyGrid.value("asset_format"), "STL")

                # Remove selected layer -> switches to remaining layer
                scene.remove_layer(stl_id)
                _flush()
                self.assertEqual(panel.activeLayerId(), pcd_id)

                # Clear scene -> back to empty state
                scene.clear_scene()
                _flush()
                self.assertEqual(panel.activeLayerId(), "")
                self.assertIs(panel._stack.currentWidget(), panel.emptyState)

                # Destroy scene -> safely unbinds without crashing
                scene.shutdown()
                scene.deleteLater()
                _flush()
                self.assertIsNone(panel.scene())
                self.assertEqual(panel.activeLayerId(), "")
            finally:
                panel.shutdown()
                panel.close()
                panel.deleteLater()
                _flush()

    def test_scene_property_review_regressions(self):
        """Regression coverage for matrix decompose, shear lock, hex typing, alpha, readonly, reset dedupe."""
        with tempfile.TemporaryDirectory(prefix="qfw_m9_reg_") as tmp:
            samples = generate_synthetic_samples(Path(tmp))
            stl_asset = read_asset(samples["stl"])
            pcd_asset = read_asset(samples["pcd"], ReadOptions(sample_step=1))

            v = VispySceneView()
            # 90 deg Z + scale (2, 1, 1) + translate (10, 0, 0)
            mat = np.array(
                [
                    [0.0, -1.0, 0.0, 10.0],
                    [2.0, 0.0, 0.0, 0.0],
                    [0.0, 0.0, 1.0, 0.0],
                    [0.0, 0.0, 0.0, 1.0],
                ],
                dtype=float,
            )
            lid = v.add_asset(stl_asset, transform=LayerTransform.from_matrix(mat))
            panel = ScenePropertyPanel(v)
            panel.resize(360, 560)
            panel.show()
            _flush()
            try:
                g = panel.propertyGrid
                self.assertAlmostEqual(g.value("pos_x"), 10.0, places=3)
                self.assertAlmostEqual(g.value("rot_z"), 90.0, places=3)
                self.assertAlmostEqual(g.value("scale_x"), 2.0, places=3)

                # Editing pos_x preserves rotation & scale (no silent loss!)
                g.setValue("pos_x", 5.0)
                _flush()
                upd = v.get_layer(lid)
                self.assertAlmostEqual(upd.transform.position[0], 5.0, places=3)
                self.assertAlmostEqual(upd.transform.rotation_deg[2], 90.0, places=3)
                self.assertAlmostEqual(upd.transform.scale[0], 2.0, places=3)

                # Reset restores identity
                self.assertTrue(panel.resetTransform())
                _flush()
                self.assertEqual(v.get_layer(lid).transform.position, (0.0, 0.0, 0.0))
                self.assertEqual(v.get_layer(lid).transform.rotation_deg, (0.0, 0.0, 0.0))

                # Non-decomposable shear matrix locks transform editors & warns
                shear_mat = np.array(
                    [
                        [1.0, 0.5, 0.0, 2.0],
                        [0.0, 1.0, 0.0, 0.0],
                        [0.0, 0.0, 1.0, 0.0],
                        [0.0, 0.0, 0.0, 1.0],
                    ],
                    dtype=float,
                )
                shear_id = v.add_asset(stl_asset, transform=LayerTransform.from_matrix(shear_mat))
                v.select_layer(shear_id)
                _flush()
                self.assertIn("剪切", str(g.value("warnings")))
                self.assertFalse(g.propertyEditor("pos_x").isEnabled())
                self.assertTrue(panel.resetTransform())
                _flush()
                self.assertTrue(g.propertyEditor("pos_x").isEnabled())

                # Switch to PCD for hex typing, alpha preservation, readonly reject, reset dedupe
                pcd_id = v.add_asset(pcd_asset)
                v.select_layer(pcd_id)
                _flush()

                # Read-only metadata cannot be tampered via setValue
                applied = []
                panel.propertyApplied.connect(lambda _l, k, val: applied.append((k, val)))
                before_name = g.value("name")
                self.assertFalse(g.setValue("name", "HACK"))
                self.assertEqual(g.value("name"), before_name)
                self.assertEqual(v.get_layer(pcd_id).name, before_name)
                self.assertEqual(applied, [])

                # Real keyboard typing of solid_color does not overwrite mid-typing
                editor = g.propertyEditor("solid_color")
                editor.setFocus()
                _flush()
                editor.selectAll()
                QTest.keyClicks(editor, "#ff0000")
                _flush()
                self.assertEqual(editor.text(), "#ff0000")
                QTest.keyClick(editor, Qt.Key_Return)
                _flush()
                self.assertEqual(g.value("solid_color"), "#ff0000")
                self.assertAlmostEqual(v.get_layer(pcd_id).solid_color[0], 1.0, places=2)

                # Invalid submit restores prior valid hex
                editor.setFocus()
                editor.selectAll()
                QTest.keyClicks(editor, "badhex")
                QTest.keyClick(editor, Qt.Key_Return)
                _flush()
                self.assertEqual(g.value("solid_color"), "#ff0000")

                # Alpha preservation on RGB-only edit
                v.set_color_mode(pcd_id, ColorMode.SOLID, color=(1.0, 0.2, 0.1, 0.4))
                panel.refresh()
                _flush()
                g.setValue("solid_color", "#00ff00")
                _flush()
                self.assertAlmostEqual(v.get_layer(pcd_id).solid_color[3], 0.4, places=3)
                self.assertAlmostEqual(v.get_layer(pcd_id).solid_color[1], 1.0, places=2)

                # Reset emits propertyApplied exactly once
                g.setValue("pos_x", 4.0)
                _flush()
                applied.clear()
                g.resetProperty("pos_x")
                _flush()
                self.assertEqual(applied, [("pos_x", 0.0)])
            finally:
                panel.shutdown()
                panel.close()
                panel.deleteLater()
                v.shutdown()
                _flush()

    def test_catalog_api_and_diff_sample_accuracy(self):
        """Verify catalog metadata APIs exist, ApprovalCard/CitationView signals match, and Diff parses."""
        from fluentkit.components.widgets.diff_view import parseUnifiedDiff
        from fluentkit.components.widgets.ai_cards import ApprovalCard, CitationView

        ai_entry = get_catalog_entry("ai-cards-diff")
        self.assertIn("diffView.setViewMode", str(ai_entry["methods"]))
        self.assertNotIn("diffView.setMode(", str(ai_entry["methods"]))
        self.assertIn("decided(object, str)", str(ai_entry["signals"]))
        self.assertIn("approved()", str(ai_entry["signals"]))
        self.assertIn("rejected()", str(ai_entry["signals"]))
        self.assertIn("citationActivated(int)", str(ai_entry["signals"]))

        # Extract diff_text from ai-cards-diff code snippet and ensure parseUnifiedDiff yields add/delete lines
        ns = {}
        exec(str(ai_entry["code"]), ns)
        files = parseUnifiedDiff(ns["diff_text"])
        self.assertEqual(len(files), 1)
        kinds = [ln.kind.value for h in files[0].hunks for ln in h.lines]
        self.assertIn("delete", kinds)
        self.assertIn("add", kinds)

        # CommandPalette catalog methods exist
        pal_entry = get_catalog_entry("command-palette")
        self.assertNotIn("setQuery", str(pal_entry["methods"]))
        self.assertIn("showPalette()", str(pal_entry["methods"]))
        self.assertIn("openPalette()", str(pal_entry["methods"]))
        self.assertIn("executeCommand", str(pal_entry["methods"]))
        self.assertIn("executeCurrent", str(pal_entry["methods"]))

    def test_echarts_catalog_and_preview_mount_paths(self):
        """Verify ECharts catalog matches ChartManager API and preview handles fallback/stub mount/cleanup."""
        import ast
        import inspect
        from unittest import mock
        from PySide6.QtWidgets import QWidget
        from fluentkit.components.charts import ChartManager, EChartsWidget
        from fluentkit.components.charts import echarts_widget as ec_mod

        # 1. Catalog metadata matches real signatures
        ec_entry = get_catalog_entry("echarts-chart")
        self.assertIn("register_chart(id, chart, config", str(ec_entry["methods"]))
        self.assertIn("setOption(opt)", str(ec_entry["methods"]))
        self.assertIn("update_chart", str(ec_entry["methods"]))
        self.assertIn("unregister_chart", str(ec_entry["methods"]))
        self.assertIn("reload_chart", str(ec_entry["methods"]))
        self.assertIn("get_chart_config", str(ec_entry["methods"]))
        for sig_tok in ("chartClicked(dict)", "pageReloaded()", "chartReloaded()", "dataUpdated(dict)"):
            self.assertIn(sig_tok, str(ec_entry["signals"]))

        # Code snippet parses, passes a valid QWidget parent to EChartsWidget, calls register_chart with 3 args + setOption
        code_text = str(ec_entry["code"])
        self.assertNotIn("PySide6-WebEngine", code_text)
        self.assertNotIn("PySide6-WebEngine", str(ec_entry.get("extraDep", "")))
        self.assertIn("PySide6-Addons", str(ec_entry.get("extraDep", "")))

        tree = ast.parse(code_text)
        reg_calls = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "register_chart"
        ]
        self.assertEqual(len(reg_calls), 1)
        self.assertEqual(len(reg_calls[0].args), 3)
        ec_calls = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "EChartsWidget"
        ]
        self.assertEqual(len(ec_calls), 1)
        self.assertGreaterEqual(len(ec_calls[0].args), 1, "EChartsWidget snippet must pass parent QWidget")
        reg_sig = inspect.signature(ChartManager.register_chart)
        self.assertIn("config", reg_sig.parameters)

        # Execute snippet with a strict parent-checking stub simulating framelesskit parent.window()
        snip_options = []

        class _StrictParentStub(QWidget):
            def __init__(self, parent=None):
                # Mimic framelesskit.webengine requiring non-None parent with .window()
                assert parent is not None and parent.window() is not None, "parent must be a valid QWidget"
                super().__init__(parent)

            def setOption(self, opt):
                snip_options.append(opt)

        ns = {}
        with mock.patch("fluentkit.components.charts.EChartsWidget", _StrictParentStub):
            exec(compile(code_text, "echarts-chart", "exec"), ns)
        try:
            self.assertEqual(ns["manager"].get_registered_charts(), ["demo"])
            self.assertEqual(snip_options, [ns["config"]])
        finally:
            ns["manager"].clear_all()
            ns["host"].close()
            ns["host"].deleteLater()
            _flush()

        # 2. Missing WebEngine degrades cleanly without referencing non-existent PySide6-WebEngine
        with mock.patch.object(ec_mod, "WEBENGINE_AVAILABLE", False):
            fb = create_preview_widget("echarts_chart")
            try:
                _flush()
                all_txt = " ".join(
                    w.text() for w in fb.findChildren(QWidget) if hasattr(w, "text") and isinstance(w.text(), str)
                )
                self.assertIn("QtWebEngine", all_txt)
                self.assertIn("PySide6-Addons", all_txt)
                self.assertNotIn("PySide6-WebEngine", all_txt)
            finally:
                fb.deleteLater()
                _flush()

        # 3. Offscreen mode skips auto-mount, and stub mount validates register_chart + setOption + theme + cleanup
        options_seen = []

        class _StubChart(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.closed = False

            def setOption(self, opt):
                options_seen.append(opt)

            def close(self):
                self.closed = True
                return super().close()

        with mock.patch("fluentkit.components.charts.EChartsWidget", _StubChart):
            preview = create_preview_widget("echarts_chart")
            try:
                _flush()
                expected = "离屏" if os.environ["QT_QPA_PLATFORM"].lower() == "offscreen" else "WebEngine 环境就绪"
                self.assertIn(expected, preview._info_label.text())
                self.assertTrue(preview._mount_button.isEnabled())

                preview._mount_real()
                _flush()
                self.assertNotIn("失败", preview._info_label.text())
                self.assertFalse(preview._mount_button.isEnabled())
                self.assertEqual(preview._chart_manager.get_registered_charts(), ["gallery_demo"])
                cfg = preview._chart_manager.get_chart_config("gallery_demo")
                self.assertIsInstance(cfg, dict)
                self.assertIn("series", cfg)
                self.assertGreaterEqual(len(options_seen), 1)
                self.assertEqual(options_seen[0], cfg)

                # Repeated click is a no-op
                first_chart = preview._mounted_state["chart"]
                preview._mount_real()
                self.assertIs(preview._mounted_state["chart"], first_chart)
                self.assertEqual(len(options_seen), 1)

                # Theme switch updates option on mounted chart
                setTheme(Theme.DARK)
                _flush()
                self.assertGreaterEqual(len(options_seen), 2)
                self.assertEqual(options_seen[-1]["title"]["textStyle"]["color"], "#e6e6e6")

                # Cleanup unregisters & closes chart
                preview.cleanup()
                self.assertTrue(preview._cleaned)
                self.assertEqual(preview._chart_manager.get_registered_charts(), [])
                self.assertTrue(first_chart.closed)
            finally:
                if hasattr(preview, "cleanup"):
                    preview.cleanup()
                preview.deleteLater()
                _flush()

    def test_m7_demo_and_gallery_scene_viewer_integration(self):
        with tempfile.TemporaryDirectory(prefix="qfw_m9_m7_") as tmp:
            demo = M7SceneViewerDemo(Path(tmp))
            try:
                _flush()
                self.assertIsInstance(demo.propertyPanel, ScenePropertyPanel)
                self.assertIs(demo.propertyPanel.scene(), demo.sceneView)
            finally:
                demo.close()
                demo.deleteLater()
                _flush()

        viewer = SceneViewerPage(autoLoadSamples=True)
        try:
            _flush()
            self.assertEqual(len(viewer.sceneView.layers()), 5)
            self.assertIsInstance(viewer.propertyPanel, ScenePropertyPanel)
            self.assertTrue(bool(viewer.propertyPanel.activeLayerId()))
        finally:
            viewer.cleanup()
            viewer.close()
            viewer.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 4. Docs single source of truth, sync idempotency & JS validation
    # ------------------------------------------------------------------
    def test_docs_sync_idempotent_and_assets_consistent(self):
        with tempfile.TemporaryDirectory(prefix="qfw_m9_docs_") as tmp:
            tmp_dir = Path(tmp)
            out1 = tmp_dir / "data-liber.js"
            txt1 = sync_liber_docs.write_data_liber_js(out1)
            txt2 = sync_liber_docs.write_data_liber_js(out1)
            self.assertEqual(txt1, txt2, "data-liber.js generation is not idempotent")

            # Committed docs/site/data-liber.js matches catalog single source
            live_data_liber = REPO_ROOT / "docs" / "site" / "data-liber.js"
            self.assertTrue(live_data_liber.exists())
            self.assertEqual(live_data_liber.read_text(encoding="utf-8"), txt1)

            # Parse JSON payload and verify every catalog entry exists
            m = re.search(r"window\.DOCS_LIBER\s*=\s*(\[[\s\S]*\]);\s*$", txt1)
            self.assertIsNotNone(m)
            pages = json.loads(m.group(1))
            doc_widget_ids = set()
            for p in pages:
                for w in p.get("widgets", []):
                    doc_widget_ids.add(w["id"])
            for entry in CATALOG:
                self.assertIn(entry["id"], doc_widget_ids)

            # Screenshots exist and match asset-dims.js
            dims_js = (REPO_ROOT / "docs" / "site" / "asset-dims.js").read_text(encoding="utf-8")
            dm = re.search(r"window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\});\s*$", dims_js)
            self.assertIsNotNone(dm)
            dims = json.loads(dm.group(1))
            for entry in CATALOG:
                rel = str(entry["screenshot"]).strip()
                if not rel:
                    continue
                shot_path = REPO_ROOT / "docs" / "site" / rel
                self.assertTrue(shot_path.exists(), f"Missing screenshot: {shot_path}")
                self.assertIn(rel, dims)
                w, h = _png_size(shot_path)
                self.assertEqual(dims[rel], [w, h], f"Dim mismatch for {rel}")

            # Idempotent asset-dims sync check
            tmp_dims = tmp_dir / "asset-dims.js"
            tmp_dims.write_text(dims_js, encoding="utf-8")
            sync_liber_docs.sync_asset_dims(tmp_dims, REPO_ROOT / "docs" / "site" / "assets" / "liber")
            self.assertEqual(tmp_dims.read_text(encoding="utf-8"), dims_js)

            # dev_metadata crossref consumed by sync_liber_docs matches all 11 docs pages
            crossref = sync_liber_docs.build_metadata_crossref()
            self.assertTrue(crossref["validationOk"], crossref["validationErrors"])
            self.assertEqual(crossref["validationWarnings"], [])
            self.assertEqual(crossref["liberPageCount"], 11)
            self.assertEqual(crossref["entryCount"], len(ALL_ENTRIES))

        # index.html & app.js integration check (new IA dataset, legacy routes preserved)
        index_html = (REPO_ROOT / "docs" / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="data-ia.js"', index_html)
        self.assertNotIn('data-top-group="liber"', index_html)
        self.assertNotIn('data-mobile-nav="liber"', index_html)
        self.assertNotIn('#/liber-gallery', index_html)
        self.assertFalse((REPO_ROOT / "docs" / "site" / "pages" / "liber-gallery.html").exists())

        app_js = (REPO_ROOT / "docs" / "site" / "app.js").read_text(encoding="utf-8")
        self.assertIn("window.DOCS_IA", app_js)
        self.assertNotIn("grp-liber", app_js)
        ia_raw = (REPO_ROOT / "docs" / "site" / "data-ia.js").read_text(encoding="utf-8")
        ia_payload = json.loads(ia_raw.split("=", 1)[1].strip().rstrip(";"))
        self.assertEqual(len(pages), 11)
        for p in pages:
            self.assertIn(p.get("topGroup"), ("official", "custom"))
            self.assertIn(p["id"], ia_payload["legacyRoutes"])
            self.assertTrue((REPO_ROOT / "docs" / "site" / "pages" / f"{p['id']}.html").exists())

        # Syntax check with node when available
        node = shutil.which("node")
        if node:
            for js_file in ("data-guides.js", "data-liber.js", "asset-dims.js", "app.js"):
                res = subprocess.run(
                    [node, "--check", str(REPO_ROOT / "docs" / "site" / js_file)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"node --check failed on {js_file}: {res.stderr}")

        # Gate 1: No unpublished/release-pending wording anywhere in docs/site or sync script
        forbidden_re = re.compile(
            r"尚未发布|未发布|尚未发包|未发包|尚未发版|未发版|仅位于[^。；\n]*源码|not yet released|not yet published|源码分支专属",
            re.IGNORECASE,
        )
        site_dir = REPO_ROOT / "docs" / "site"
        check_files = [
            site_dir / "data-guides.js",
            site_dir / "data-official.js",
            site_dir / "data-custom.js",
            site_dir / "data-liber.js",
            site_dir / "app.js",
            site_dir / "index.html",
            site_dir / "scripts" / "generate_seo.mjs",
            REPO_ROOT / "scripts" / "sync_liber_docs.py",
        ] + sorted((site_dir / "pages").glob("*.html"))
        for cf in check_files:
            txt = cf.read_text(encoding="utf-8")
            self.assertIsNone(forbidden_re.search(txt), f"Unpublished wording found in {cf}")

        # Gate 2: Changelog page exists in nav, static pages, sitemap, and has valid links
        self.assertIn('"pageId": "changelog"', (site_dir / "data-ia.js").read_text(encoding="utf-8"))
        self.assertTrue((site_dir / "pages" / "changelog.html").exists())
        sitemap = (site_dir / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("pages/changelog.html", sitemap)
        guides_txt = (site_dir / "data-guides.js").read_text(encoding="utf-8")
        self.assertIn("id: 'changelog'", guides_txt)
        self.assertIn("1.11.3.post1", guides_txt)
        self.assertIn("v1.11.3", guides_txt)
        self.assertIn("v1.6.0", guides_txt)
        for target_id in set(re.findall(r"#/([a-z0-9-]+)", guides_txt)):
            self.assertTrue(
                (site_dir / "pages" / f"{target_id}.html").exists(),
                f"Broken internal link #/{target_id} in data-guides.js",
            )

        # Gate 3: All 3 real-GL 3D scene screenshots exist, match asset-dims.js, and are substantial PNGs
        dims_js = (site_dir / "asset-dims.js").read_text(encoding="utf-8")
        dims_all = json.loads(re.search(r"window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\});\s*$", dims_js).group(1))
        for fname in ("scene-viewer-page.png", "scene-property-panel.png", "scene-overlays-measure.png"):
            rel = f"assets/liber/{fname}"
            sp = site_dir / rel
            self.assertTrue(sp.exists(), f"Missing 3D screenshot {sp}")
            self.assertGreater(sp.stat().st_size, 30000, f"3D screenshot suspiciously small: {sp}")
            self.assertEqual(dims_all[rel], list(_png_size(sp)))

    # ------------------------------------------------------------------
    # 5. Base import works without NumPy / Vispy & catalog is pure Python
    # ------------------------------------------------------------------
    def test_base_import_and_catalog_without_numpy_or_vispy(self):
        code = """
import sys
sys.modules['numpy'] = None
sys.modules['vispy'] = None
import fluentkit
assert hasattr(fluentkit, 'PushButton')
from examples.liber_gallery.catalog import CATALOG, CATEGORIES
assert len(CATEGORIES) == 11
assert len(CATALOG) >= 36
print('OK_NO_NUMPY_VISPY')
"""
        res = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}\nstdout: {res.stdout}")
        self.assertIn("OK_NO_NUMPY_VISPY", res.stdout)

    def test_post6_new_pages_aliases_and_static_example_signatures(self):
        """Regression: post6 pages/routes/search aliases, ToggleButton public alias, and static AST signature checks."""
        import ast
        import importlib
        import inspect

        site_dir = REPO_ROOT / "docs" / "site"
        app_js = (site_dir / "app.js").read_text(encoding="utf-8")
        sitemap = (site_dir / "sitemap.xml").read_text(encoding="utf-8")
        index_html = (site_dir / "index.html").read_text(encoding="utf-8")
        guides_txt = (site_dir / "data-guides.js").read_text(encoding="utf-8")

        def _load_json_array(filename: str):
            raw = (site_dir / filename).read_text(encoding="utf-8")
            payload = raw.split("=", 1)[1].strip().rstrip(";")
            return json.loads(payload)

        official_pages = _load_json_array("data-official.js")
        custom_pages = _load_json_array("data-custom.js")
        custom_by_id = {p["id"]: p for p in custom_pages}
        official_by_id = {p["id"]: p for p in official_pages}

        # 1. New IA pages exist in data, static HTML, sitemap, and noscript;
        #    the legacy post6 pages remain as static redirects and legacy routes.
        ia_raw = (site_dir / "data-ia.js").read_text(encoding="utf-8")
        ia_payload = json.loads(ia_raw.split("=", 1)[1].strip().rstrip(";"))
        new_page_ids = ("data-workspace", "workspace-tools", "ai-conversations")
        new_ia_page_ids = ("engineering-data", "engineering-workspace", "engineering-ai")
        for pid in new_ia_page_ids:
            self.assertIn(f'"id": "{pid}"', ia_raw)
            self.assertTrue((site_dir / "pages" / f"{pid}.html").exists())
            self.assertIn(f"pages/{pid}.html", sitemap)
            self.assertIn(f'href="pages/{pid}.html"', index_html)
        for pid in new_page_ids:
            self.assertIn(pid, custom_by_id)
            self.assertIn(pid, ia_payload["legacyRoutes"])
            legacy_html = (site_dir / "pages" / f"{pid}.html").read_text(encoding="utf-8")
            self.assertIn('http-equiv="refresh"', legacy_html)
            self.assertIn(f"pages/{pid}.html", sitemap)
        self.assertTrue(any(w["id"] == "VispyM15Extensions" for w in custom_by_id["vispy"]["widgets"]))

        # New basic categories (charts / drawing / AI) exist in IA, static pages, sitemap and index.
        top_categories = {s["id"]: [c["id"] for c in s["categories"]] for s in ia_payload["sections"]}
        self.assertEqual(top_categories["basic"][-3:], ["charts", "drawing", "ai"])
        self.assertEqual(
            top_categories["engineering"],
            ["eng-data", "eng-workspace", "eng-drawing", "eng-ai", "eng-charts"],
        )
        for pid in ("basic-charts", "basic-drawing", "basic-ai"):
            self.assertIn(f'"id": "{pid}"', ia_raw)
            self.assertTrue((site_dir / "pages" / f"{pid}.html").exists())
            self.assertTrue((site_dir / "en" / "pages" / f"{pid}.html").exists())
            self.assertIn(f"pages/{pid}.html", sitemap)
            self.assertIn(f'href="pages/{pid}.html"', index_html)
            en_html = (site_dir / "en" / "pages" / f"{pid}.html").read_text(encoding="utf-8")
            self.assertIn(
                f'rel="canonical" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/{pid}.html"',
                en_html,
            )
        charts_html = (site_dir / "pages" / "basic-charts.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/charts/LineChart.png", charts_html)
        drawing_html = (site_dir / "pages" / "basic-drawing.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/drawing/ImageAsset.png", drawing_html)
        ai_html = (site_dir / "pages" / "basic-ai.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/ai/StreamingChatView.png", ai_html)

        # 2. Search indexes aliases; ToggleButton is mapped as public alias of TogglePushButton
        self.assertIn("(w.aliases || []).join(' ')", app_js)
        self.assertIs(q.ToggleButton, q.TogglePushButton)
        tpb = next(
            w
            for g in official_by_id["buttons"]["widgetGroups"]
            for w in g["widgets"]
            if w["id"] == "TogglePushButton"
        )
        self.assertIn("ToggleButton", tpb.get("aliases", []))
        self.assertIsNone(
            re.search(r"内部辅助子控件 / 基类[^\n]*ToggleButton", guides_txt),
            "ToggleButton must not be classified as an internal helper/base class",
        )
        chat_msg = next(w for w in custom_by_id["chat-native"]["widgets"] if w["id"] == "ChatMessageWidget")
        self.assertIn("CodeBlock", chat_msg.get("aliases", []))

        # 3. Static AST + importlib verification for importHint and key example calls (no arbitrary exec)
        checked_widgets = []
        for pid in new_page_ids:
            page = custom_by_id[pid]
            for stmt in (page.get("importHint") or "").splitlines():
                stmt = stmt.strip()
                if not stmt:
                    continue
                tree = ast.parse(stmt)
                for node in tree.body:
                    self.assertIsInstance(node, ast.ImportFrom)
                    mod = importlib.import_module(node.module)
                    for alias in node.names:
                        self.assertTrue(hasattr(mod, alias.name), f"Missing {node.module}.{alias.name}")
            checked_widgets.extend(page["widgets"])
        checked_widgets.append(
            next(w for w in custom_by_id["vispy"]["widgets"] if w["id"] == "VispyM15Extensions")
        )

        # Ensure ExtendedToolCallCard example directly demonstrates ExtendedToolCallCard & EditableApprovalCard
        ext_card_entry = next(w for w in custom_by_id["ai-conversations"]["widgets"] if w["id"] == "ExtendedToolCallCard")
        self.assertIn("ExtendedToolCallCard(", ext_card_entry["code"])
        self.assertIn("EditableApprovalCard(", ext_card_entry["code"])
        self.assertNotIn("SuggestionCardGroup(", ext_card_entry["code"])

        key_classes = {
            "TreeGridNode",
            "FluentTreeGrid",
            "AsyncPagedWindowCache",
            "RequestEpochGuard",
            "SubmissionLock",
            "MockEventReplayer",
            "ConversationCoordinator",
            "ExtendedToolCallCard",
            "EditableApprovalCard",
            "ToolCallRecord",
            "ApprovalRecord",
            "WorkspaceManager",
            "DocumentTabView",
            "RemoteMultiSelector",
            "AsyncFormWizard",
            "SuggestionCardGroup",
            "StreamingMarkdownParser",
        }
        seen_calls = set()
        for w in checked_widgets:
            code = w.get("code", "")
            tree = ast.parse(code)
            imported = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    mod = importlib.import_module(node.module)
                    for alias in node.names:
                        self.assertTrue(hasattr(mod, alias.name), f"{w['id']}: missing {node.module}.{alias.name}")
                        imported[alias.asname or alias.name] = getattr(mod, alias.name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in key_classes:
                    target = imported.get(node.func.id)
                    self.assertIsNotNone(target, f"{w['id']}: call to unimported {node.func.id}")
                    sig = inspect.signature(target)
                    args = [object() for _ in node.args]
                    kwargs = {kw.arg: object() for kw in node.keywords if kw.arg is not None}
                    try:
                        sig.bind(*args, **kwargs)
                    except TypeError as exc:
                        self.fail(f"{w['id']}: invalid call signature for {node.func.id}: {exc}")
                    seen_calls.add(node.func.id)
        for req in ("TreeGridNode", "AsyncPagedWindowCache", "MockEventReplayer", "ExtendedToolCallCard", "EditableApprovalCard", "WorkspaceManager"):
            self.assertIn(req, seen_calls, f"Expected static call verification for {req}")

        # 4. Bounded controlled smoke check on fixed classes (direct Python calls, no exec)
        from fluentkit.components.data_workspace import AsyncPagedWindowCache, RequestEpochGuard, TreeGridNode
        from fluentkit.components.conversations import (
            ApprovalRecord,
            ConversationCoordinator,
            EditableApprovalCard,
            ExtendedToolCallCard,
            MockEventReplayer,
            StreamingMarkdownParser,
            ToolCallRecord,
            buildSampleEvents,
        )
        from fluentkit.components.workspace import DocumentTabView, WorkspaceManager

        node_obj = TreeGridNode(nodeId="root", data={"name": "工作区"}, children=[])
        self.assertEqual(node_obj.nodeId, "root")
        cache = AsyncPagedWindowCache(totalCount=100, pageSize=50, maxCachedPages=3, guard=RequestEpochGuard())
        self.assertIsNotNone(cache)
        coord = ConversationCoordinator()
        replayer = MockEventReplayer(coord, buildSampleEvents())
        replayer.replayAll()
        tc = ExtendedToolCallCard(ToolCallRecord(callId="c1", toolName="read_file", status="succeeded"))
        ec = EditableApprovalCard(ApprovalRecord(approvalId="a1", title="Apply patch", diffText="-a\n+b"))
        host = q.FluentDockHost()
        wm = WorkspaceManager(dockHost=host, documentTabs=DocumentTabView())
        md = StreamingMarkdownParser()
        self.assertTrue(len(md.parse("Hello **Fluent**\n\n```python\nprint(1)\n```", highlightCode=True)) >= 1)
        self.assertIsNotNone(wm)
        for widget in (tc, ec, host):
            widget.deleteLater()
        _flush()

    def test_vispy_secondary_context_cleanup_ownership(self):
        """Private _secondary_context cleanup releases only its own valid current context."""
        import weakref
        from unittest.mock import MagicMock, patch
        from PySide6.QtGui import QOpenGLContext
        import fluentkit.components.vispy.vispy_canvas as vc_mod
        from fluentkit.components.widgets._m3_utils import isQtValid

        # 1. Unit checks for ownership, weakref, idempotency, and strict RuntimeError handling
        self.assertFalse(vc_mod._release_secondary_context_if_current(None))

        ctx = MagicMock()
        other = MagicMock()
        with patch.object(vc_mod, "isQtValid", return_value=True), \
             patch.object(QOpenGLContext, "currentContext", return_value=None):
            self.assertFalse(vc_mod._release_secondary_context_if_current(ctx))
            ctx.doneCurrent.assert_not_called()

        with patch.object(vc_mod, "isQtValid", return_value=True), \
             patch.object(QOpenGLContext, "currentContext", return_value=other):
            self.assertFalse(vc_mod._release_secondary_context_if_current(ctx))
            ctx.doneCurrent.assert_not_called()

        with patch.object(vc_mod, "isQtValid", return_value=False), \
             patch.object(QOpenGLContext, "currentContext", return_value=ctx):
            self.assertFalse(vc_mod._release_secondary_context_if_current(ctx))
            ctx.doneCurrent.assert_not_called()

        class _WeakCtx:
            def __init__(self):
                self.calls = 0

            def doneCurrent(self):
                self.calls += 1

        wctx = _WeakCtx()
        with patch.object(vc_mod, "isQtValid", return_value=True), \
             patch.object(QOpenGLContext, "currentContext", return_value=wctx):
            self.assertTrue(vc_mod._release_secondary_context_if_current(weakref.ref(wctx)))
            self.assertEqual(wctx.calls, 1)

        with patch.object(vc_mod, "isQtValid", return_value=True), \
             patch.object(QOpenGLContext, "currentContext", return_value=None):
            self.assertFalse(vc_mod._release_secondary_context_if_current(weakref.ref(wctx)))
            self.assertEqual(wctx.calls, 1)

        failing = MagicMock()
        failing.doneCurrent.side_effect = RuntimeError("unexpected GL error")
        with patch.object(vc_mod, "isQtValid", return_value=True), \
             patch.object(QOpenGLContext, "currentContext", return_value=failing):
            with self.assertRaisesRegex(RuntimeError, "unexpected GL error"):
                vc_mod._release_secondary_context_if_current(failing)

        destroyed_mid_call = MagicMock()
        destroyed_mid_call.doneCurrent.side_effect = RuntimeError("Internal C++ object already deleted.")
        with patch.object(vc_mod, "isQtValid", side_effect=[True, True, False]), \
             patch.object(QOpenGLContext, "currentContext", return_value=destroyed_mid_call):
            self.assertFalse(vc_mod._release_secondary_context_if_current(destroyed_mid_call))

        # 2. Public API stays clean (no new public release_secondary_context symbol)
        self.assertFalse(hasattr(vc_mod.VispyCanvasBase, "release_secondary_context"))
        self.assertTrue(hasattr(vc_mod.VispyCanvasBase, "_release_secondary_context"))

        # 3. Two real VispySceneView instances: closing non-current must not disturb current
        if not vc_mod.VISPY_AVAILABLE:
            return
        v1 = VispySceneView()
        v2 = VispySceneView()
        _flush()
        try:
            sec1 = getattr(getattr(v1.canvas, "native_widget", None), "_secondary_context", None)
            sec2 = getattr(getattr(v2.canvas, "native_widget", None), "_secondary_context", None)
            cur_before = QOpenGLContext.currentContext()

            # Determine which scene owns the currently bound secondary context (if any)
            if cur_before is not None and isQtValid(cur_before) and sec1 is not None and cur_before == sec1:
                non_current_view, current_view, current_sec = v2, v1, sec1
            elif cur_before is not None and isQtValid(cur_before) and sec2 is not None and cur_before == sec2:
                non_current_view, current_view, current_sec = v1, v2, sec2
            else:
                non_current_view, current_view, current_sec = v1, v2, None

            # Closing the non-current scene must not disturb the current context
            non_current_view.shutdown()
            non_current_view.close()
            _flush()
            cur_after_non_current = QOpenGLContext.currentContext()
            if current_sec is not None:
                self.assertIsNotNone(cur_after_non_current)
                self.assertEqual(cur_after_non_current, current_sec)
            else:
                self.assertEqual(cur_after_non_current, cur_before)

            # Closing the current scene releases its own secondary context (and is idempotent)
            current_view.shutdown()
            current_view.shutdown()
            current_view.close()
            _flush()
            cur_after_current = QOpenGLContext.currentContext()
            if current_sec is not None:
                self.assertTrue(cur_after_current is None or cur_after_current != current_sec)
            else:
                for sec in (sec1, sec2):
                    if sec is not None and isQtValid(sec):
                        self.assertTrue(cur_after_current is None or cur_after_current != sec)
        finally:
            for view in (v1, v2):
                view.shutdown()
                view.close()
                view.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
