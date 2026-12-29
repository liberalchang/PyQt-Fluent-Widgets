# coding:utf-8
"""Deterministic QTest regressions for M26.3:
FilterBatchEditPage adaptive layout at 960x680 and 1280x820 across
en_US & zh_CN x Light / Dark / High Contrast, keyboard Escape focus return,
Tab chain reachability, localized accessibleName(), hit-test ownership, and WCAG contrast.
"""

import os
from pathlib import Path
import re
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QWidget

from qfluentwidgets import (
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    SemanticColor,
    Theme,
    designTokens,
    resetDesignTokens,
    semanticColor,
    setTheme,
)
from qfluentwidgets.common.design_tokens import MaterialMode
from qfluentwidgets.common.material_surface import is_high_contrast
from qfluentwidgets.common.theme_a11y import composite_color, contrast_ratio

from examples.app_workflows.filter_batch_edit_app import (
    ConflictRecord,
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
    FilterBatchEditWindow,
)


def _flush(rounds: int = 4):
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _page_rect(widget: QWidget, page: QWidget) -> QRect:
    top_left = widget.mapTo(page, widget.rect().topLeft())
    return QRect(top_left, widget.size())


def _is_same_or_descendant(candidate, ancestor: QWidget) -> bool:
    cur = candidate
    while cur is not None:
        if cur is ancestor:
            return True
        cur = cur.parentWidget()
    return False


class TestM26FilterBatchLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        designTokens.setMaterialMode(MaterialMode.SOLID)
        setTheme(Theme.LIGHT)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        designTokens.setMaterialMode(MaterialMode.SOLID)
        setTheme(Theme.LIGHT)
        _flush()

    def _make_page(
        self,
        *,
        language: str = "zh_CN",
        size: tuple = (960, 680),
        total_rows: int = 100_000,
        page_size: int = 100,
        theme: Theme = Theme.LIGHT,
        material: MaterialMode = MaterialMode.SOLID,
    ):
        designTokens.setMaterialMode(material)
        setTheme(theme)
        source = Deterministic100kPagedDataSource(totalRows=total_rows)
        page = FilterBatchEditPage(
            source=source,
            totalRows=total_rows,
            pageSize=page_size,
            maxCachedPages=3,
            language=language,
        )
        page.resize(*size)
        page.show()
        _flush()
        return page, source

    def _dispose_page(self, page: FilterBatchEditPage):
        page.dispose()
        page.close()
        page.deleteLater()
        _flush()

    def _field_label(self, page: FilterBatchEditPage, field_key: str) -> QLabel:
        fw = page.batchForm.fieldWidget(field_key)
        self.assertIsNotNone(fw)
        row = fw.parentWidget()
        label = getattr(row, "_label", None)
        self.assertIsInstance(label, QLabel)
        return label

    def _seed_conflict(self, page: FilterBatchEditPage, source: Deterministic100kPagedDataSource):
        rec = source.getRecordById(1)
        conflict = ConflictRecord(
            rowId=1,
            name=str(rec.get("name", "asset_00000")),
            localChanges={"owner": "local-team"},
            remoteRecord=dict(rec, owner="remote-team"),
            expectedRevision=1,
            serverRevision=2,
            beforeSnapshot=dict(rec),
        )
        page._showConflicts([conflict])
        _flush()

    def _assert_no_pairwise_overlap(self, widgets, page: FilterBatchEditPage, group_name: str):
        visible = [w for w in widgets if w is not None and w.isVisible()]
        rects = [(w.objectName() or type(w).__name__, _page_rect(w, page)) for w in visible]
        for i in range(len(rects)):
            name_a, rect_a = rects[i]
            for j in range(i + 1, len(rects)):
                name_b, rect_b = rects[j]
                inter = rect_a.intersected(rect_b)
                self.assertTrue(
                    inter.isEmpty(),
                    f"Overlap in {group_name} ({page.language()} {page.width()}x{page.height()}): "
                    f"{name_a} {rect_a.getRect()} vs {name_b} {rect_b.getRect()} -> {inter.getRect()}",
                )

    def _assert_buttons_unclipped(self, buttons, page: FilterBatchEditPage, context: str):
        for btn in buttons:
            if not btn.isVisible():
                continue
            self.assertGreaterEqual(
                btn.width(),
                btn.sizeHint().width(),
                f"Clipped button in {context} ({page.language()} {page.width()}x{page.height()}): "
                f"{btn.objectName()} text={btn.text()!r} width={btn.width()} < sizeHint={btn.sizeHint().width()}",
            )

    def _assert_hit_test_ownership(self, buttons, page: FilterBatchEditPage, context: str):
        for btn in buttons:
            if not btn.isVisible():
                continue
            if page.rightScrollArea.isAncestorOf(btn):
                page.rightScrollArea.ensureWidgetVisible(btn, 0, 12)
                _flush(2)
            center_in_page = btn.mapTo(page, btn.rect().center())
            self.assertTrue(
                page.rect().contains(center_in_page),
                f"Button outside page in {context}: {btn.objectName()} center={center_in_page} page={page.rect()}",
            )
            hit = page.childAt(center_in_page)
            self.assertTrue(
                _is_same_or_descendant(hit, btn),
                f"Hit-test mismatch in {context} ({page.language()} {page.width()}x{page.height()}): "
                f"{btn.objectName()} center={center_in_page} hit={hit!r}",
            )

    # ------------------------------------------------------------------
    # 1. Minimum width, resize fidelity, overlap, clipping, hit-testing
    # ------------------------------------------------------------------
    def test_adaptive_geometry_matrix_sizes_languages_themes(self):
        matrix = [
            ("zh_CN", (960, 680), Theme.LIGHT, MaterialMode.SOLID),
            ("en_US", (960, 680), Theme.LIGHT, MaterialMode.SOLID),
            ("en_US", (960, 680), Theme.DARK, MaterialMode.SOLID),
            ("en_US", (960, 680), Theme.LIGHT, MaterialMode.HIGH_CONTRAST),
            ("zh_CN", (960, 680), Theme.DARK, MaterialMode.HIGH_CONTRAST),
            ("zh_CN", (1280, 820), Theme.LIGHT, MaterialMode.SOLID),
            ("en_US", (1280, 820), Theme.DARK, MaterialMode.SOLID),
            ("en_US", (1280, 820), Theme.DARK, MaterialMode.HIGH_CONTRAST),
        ]
        for lang, size, theme, material in matrix:
            with self.subTest(lang=lang, size=size, theme=theme.name, material=material.value):
                page, source = self._make_page(
                    language=lang, size=size, theme=theme, material=material
                )
                try:
                    page.pageStatusLabel.setText("Status OK")
                    _flush()

                    # Hard width constraint
                    self.assertLessEqual(
                        page.minimumSizeHint().width(),
                        960,
                        f"minimumSizeHint().width()={page.minimumSizeHint().width()} > 960 for {lang}",
                    )
                    self.assertEqual(page.width(), size[0])
                    self.assertEqual(page.height(), size[1])

                    # Zero overlap across all sibling groups
                    self._assert_no_pairwise_overlap(
                        [page.titleLabel, page.selectedChip, page.cacheChip, page.writesChip, page.langButton],
                        page,
                        "header",
                    )
                    self._assert_no_pairwise_overlap(
                        [page.searchEdit, page.statusFilter, page.sizeWidget, page.applyFilterBtn, page.resetFilterBtn],
                        page,
                        "filterFrame",
                    )
                    self._assert_no_pairwise_overlap(
                        [
                            page.faultLabel,
                            page.faultSlowBtn,
                            page.faultErrorBtn,
                            page.faultSaveErrBtn,
                            page.faultEmptyBtn,
                            page.faultConflictBtn,
                            page.faultDupBtn,
                        ],
                        page,
                        "faultFrame",
                    )
                    self._assert_no_pairwise_overlap(
                        [page.pager, page.pageStatusLabel],
                        page,
                        "pagerContainer",
                    )
                    self._assert_no_pairwise_overlap(
                        [page.submitBatchBtn, page.undoBtn, page.clearSelBtn],
                        page,
                        "batchButtons",
                    )

                    # Pager must stay completely inside gridPane
                    pager_r = _page_rect(page.pager, page)
                    grid_pane_r = _page_rect(page.gridPane, page)
                    self.assertLessEqual(
                        pager_r.right(),
                        grid_pane_r.right() + 1,
                        f"Pager overflows gridPane: pager={pager_r.getRect()} gridPane={grid_pane_r.getRect()}",
                    )

                    action_buttons = [
                        page.langButton,
                        page.applyFilterBtn,
                        page.resetFilterBtn,
                        page.faultSlowBtn,
                        page.faultErrorBtn,
                        page.faultSaveErrBtn,
                        page.faultEmptyBtn,
                        page.faultConflictBtn,
                        page.faultDupBtn,
                        page.submitBatchBtn,
                        page.undoBtn,
                        page.clearSelBtn,
                    ]
                    self._assert_buttons_unclipped(action_buttons, page, "default")
                    self._assert_hit_test_ownership(action_buttons, page, "default")

                    # Open conflict panel and verify vertical scrolling + zero overlap/clipping
                    self._seed_conflict(page, source)
                    self.assertTrue(page.conflictFrame.isVisible())
                    self.assertEqual(page.width(), size[0])
                    self.assertLessEqual(page.minimumSizeHint().width(), 960)
                    self.assertEqual(
                        page.rightScrollArea.horizontalScrollBarPolicy(),
                        Qt.ScrollBarAlwaysOff,
                    )
                    conflict_buttons = [
                        page.keepRemoteBtn,
                        page.forceOverwriteBtn,
                        page.conflictUndoBtn,
                    ]
                    self._assert_no_pairwise_overlap(conflict_buttons, page, "conflictButtons")
                    self._assert_buttons_unclipped(
                        [page.submitBatchBtn, page.undoBtn, page.clearSelBtn, *conflict_buttons],
                        page,
                        "conflictOpen",
                    )
                    self._assert_hit_test_ownership(
                        [page.submitBatchBtn, page.undoBtn, page.clearSelBtn, *conflict_buttons],
                        page,
                        "conflictOpen",
                    )
                    # Batch form keeps full usable height inside scroll area
                    self.assertGreaterEqual(page.batchForm.height(), page.batchForm.minimumSizeHint().height())
                finally:
                    self._dispose_page(page)

    def test_window_minimum_size_is_960x680(self):
        win = FilterBatchEditWindow(totalRows=200, pageSize=20, maxCachedPages=3, language="en_US")
        try:
            self.assertEqual(win.minimumSize(), QSize(960, 680))
            win.resize(960, 680)
            win.show()
            _flush()
            self.assertEqual(win.width(), 960)
            self.assertEqual(win.height(), 680)
            self.assertLessEqual(win.page.minimumSizeHint().width(), 960)
        finally:
            win.close()
            win.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 2. Escape focus return (preserving user drafts) & Tab chain
    # ------------------------------------------------------------------
    def test_escape_returns_focus_to_grid_preserving_drafts(self):
        page, source = self._make_page(language="en_US", size=(960, 680), total_rows=100, page_size=20)
        try:
            self._seed_conflict(page, source)
            page.searchEdit.setText("asset_draft")
            owner_w = page.batchForm.fieldWidget("owner")
            notes_w = page.batchForm.fieldWidget("notes")
            owner_w.setText("draft-team")
            notes_w.setText("keep-this-note")
            _flush()

            targets = [
                ("searchEdit", page.searchEdit),
                ("statusFilter", page.statusFilter),
                ("sizeSlider", page.sizeSlider),
                ("batchForm.owner", owner_w),
                ("batchForm.notes", notes_w),
                ("batchForm.status", page.batchForm.fieldWidget("status")),
                ("conflictTable", page.conflictTable),
            ]
            for label, widget in targets:
                with self.subTest(target=label):
                    if page.rightScrollArea.isAncestorOf(widget):
                        page.rightScrollArea.ensureWidgetVisible(widget, 0, 12)
                    widget.setFocus()
                    _flush(2)
                    QTest.keyClick(widget, Qt.Key_Escape)
                    _flush(2)
                    self.assertTrue(
                        page.grid.view().hasFocus(),
                        f"Esc from {label} did not return focus to grid.view()",
                    )
                    # Drafts MUST remain intact
                    self.assertEqual(page.searchEdit.text(), "asset_draft")
                    self.assertEqual(owner_w.text(), "draft-team")
                    self.assertEqual(notes_w.text(), "keep-this-note")
        finally:
            self._dispose_page(page)

    def test_tab_chain_reachability_and_order(self):
        page, source = self._make_page(language="en_US", size=(960, 680), total_rows=100, page_size=20)
        try:
            self._seed_conflict(page, source)
            expected_chain = [
                page.langButton,
                page.searchEdit,
                page.statusFilter,
                page.sizeSlider,
                page.applyFilterBtn,
                page.resetFilterBtn,
                page.faultSlowBtn,
                page.faultErrorBtn,
                page.faultSaveErrBtn,
                page.faultEmptyBtn,
                page.faultConflictBtn,
                page.faultDupBtn,
                page.grid.view(),
                page.pager,
                page.pager.jumpEdit,
                page.batchForm.fieldWidget("status"),
                page.batchForm.fieldWidget("owner"),
                page.batchForm.fieldWidget("priority"),
                page.batchForm.fieldWidget("readonly"),
                page.batchForm.fieldWidget("notes"),
                page.submitBatchBtn,
                page.clearSelBtn,  # undoBtn is disabled when stack is empty
                page.conflictTable,
                page.keepRemoteBtn,
                page.forceOverwriteBtn,
            ]
            # Verify Qt's nextInFocusChain traverses expected_chain in order
            positions = []
            visited = []
            cur = page.langButton
            for _ in range(80):
                if cur in visited:
                    break
                visited.append(cur)
                nxt = cur.nextInFocusChain()
                if nxt is None:
                    break
                cur = nxt
            for w in expected_chain:
                self.assertIn(
                    w,
                    visited,
                    f"Widget {w.objectName() or type(w).__name__} unreachable in focus chain",
                )
                positions.append(visited.index(w))
            self.assertEqual(
                positions,
                sorted(positions),
                f"Focus chain out of expected order: {[(w.objectName(), p) for w, p in zip(expected_chain, positions)]}",
            )
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 3. Localized accessibleName() in both zh_CN and en_US
    # ------------------------------------------------------------------
    def test_accessible_names_localized_in_zh_and_en(self):
        page, source = self._make_page(language="zh_CN", size=(960, 680), total_rows=100, page_size=20)
        try:
            self._seed_conflict(page, source)
            page.errorBanner.setVisible(True)
            _flush()
            named_widgets = [
                ("langButton", page.langButton),
                ("searchEdit", page.searchEdit),
                ("statusFilter", page.statusFilter),
                ("sizeSlider", page.sizeSlider),
                ("applyFilterBtn", page.applyFilterBtn),
                ("resetFilterBtn", page.resetFilterBtn),
                ("faultSlowBtn", page.faultSlowBtn),
                ("faultErrorBtn", page.faultErrorBtn),
                ("faultSaveErrBtn", page.faultSaveErrBtn),
                ("faultEmptyBtn", page.faultEmptyBtn),
                ("faultConflictBtn", page.faultConflictBtn),
                ("faultDupBtn", page.faultDupBtn),
                ("retryButton", page.retryButton),
                ("grid.view", page.grid.view()),
                ("pager", page.pager),
                ("pager.jumpEdit", page.pager.jumpEdit),
                ("batchForm", page.batchForm),
                ("batchForm.status", page.batchForm.fieldWidget("status")),
                ("batchForm.owner", page.batchForm.fieldWidget("owner")),
                ("batchForm.priority", page.batchForm.fieldWidget("priority")),
                ("batchForm.readonly", page.batchForm.fieldWidget("readonly")),
                ("batchForm.notes", page.batchForm.fieldWidget("notes")),
                ("submitBatchBtn", page.submitBatchBtn),
                ("undoBtn", page.undoBtn),
                ("clearSelBtn", page.clearSelBtn),
                ("conflictTable", page.conflictTable),
                ("keepRemoteBtn", page.keepRemoteBtn),
                ("forceOverwriteBtn", page.forceOverwriteBtn),
                ("conflictUndoBtn", page.conflictUndoBtn),
            ]
            zh_names = {}
            for key, w in named_widgets:
                name = w.accessibleName().strip()
                self.assertTrue(name, f"Empty zh_CN accessibleName on {key}")
                zh_names[key] = name

            page.setLanguage("en_US")
            _flush()
            for key, w in named_widgets:
                name = w.accessibleName().strip()
                self.assertTrue(name, f"Empty en_US accessibleName on {key}")
                self.assertNotEqual(
                    name,
                    zh_names[key],
                    f"accessibleName did not localize between zh_CN and en_US on {key}: {name!r}",
                )
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 4. WCAG contrast ratios across Light / Dark / High Contrast
    # ------------------------------------------------------------------
    def test_wcag_contrast_light_dark_and_high_contrast(self):
        modes = [
            ("Light", Theme.LIGHT, MaterialMode.SOLID, False),
            ("Dark", Theme.DARK, MaterialMode.SOLID, False),
            ("HighContrast-Light", Theme.LIGHT, MaterialMode.HIGH_CONTRAST, True),
            ("HighContrast-Dark", Theme.DARK, MaterialMode.HIGH_CONTRAST, True),
        ]
        for label, theme, material, expect_hc in modes:
            with self.subTest(mode=label):
                page, _source = self._make_page(
                    language="en_US", size=(960, 680), total_rows=40, page_size=20, theme=theme, material=material
                )
                try:
                    self.assertEqual(is_high_contrast(page), expect_hc)
                    if expect_hc:
                        self.assertIn("2px solid", page.styleSheet())
                    else:
                        self.assertIn("1px solid", page.styleSheet())

                    bg_base = semanticColor(SemanticColor.BG_BASE, theme, page)
                    surface = composite_color(semanticColor(SemanticColor.BG_SURFACE, theme, page), bg_base)
                    fg_primary = semanticColor(SemanticColor.TEXT_PRIMARY, theme, page)
                    fg_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, theme, page)
                    accent = semanticColor(SemanticColor.ACCENT, theme, page)
                    err_fg = semanticColor(SemanticColor.ERROR, theme, page)
                    err_bg = composite_color(semanticColor(SemanticColor.ERROR_BG, theme, page), bg_base)
                    warn_fg = semanticColor(SemanticColor.WARNING, theme, page)
                    warn_bg = composite_color(semanticColor(SemanticColor.WARNING_BG, theme, page), bg_base)

                    self.assertGreaterEqual(contrast_ratio(fg_primary, bg_base), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_primary, surface), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_secondary, surface), 4.5)
                    self.assertGreaterEqual(contrast_ratio(err_fg, err_bg), 4.5)
                    self.assertGreaterEqual(contrast_ratio(warn_fg, warn_bg), 4.5)
                    self.assertGreaterEqual(contrast_ratio(accent, surface), 3.0)
                finally:
                    self._dispose_page(page)

    # ------------------------------------------------------------------
    # 5. English locale purity, display/value split, zh_CN default retained
    # ------------------------------------------------------------------
    def test_english_dark_960x680_has_no_visible_chinese_and_keeps_chinese_default(self):
        page, source = self._make_page(
            language="en_US",
            size=(960, 680),
            total_rows=500,
            page_size=50,
            theme=Theme.DARK,
        )
        try:
            self.assertEqual(page.language(), "en_US")
            self.assertEqual(page.locale().name(), "en_US")
            self.assertEqual(page.grid.sourceModel().rowCount(), 50)

            # Grid footer and its accessible names are translated, not Chinese
            self.assertEqual(page.grid._selectionSummaryLabel.text(), "Checked 0 · Selected 0")
            self.assertEqual(page.grid._countSummaryLabel.text(), "50 rows")
            self.assertEqual(page.grid._selectionSummaryLabel.accessibleName(), "Selection summary")
            self.assertEqual(page.grid._countSummaryLabel.accessibleName(), "Record count")

            # Column headers and displayed type cells are localised display text
            columns = page.grid.columns()
            titles = [col.title for col in columns]
            self.assertEqual(
                titles,
                ["ID", "Name", "Type", "Status", "Size (KB)", "Owner", "Priority", "Read-only", "Notes"],
            )
            for title in titles:
                self.assertIsNone(_CJK_RE.search(title), f"Chinese header in en_US page: {title!r}")

            model = page.grid.sourceModel()
            type_idx = next(i for i, col in enumerate(columns) if col.key == "type_label")
            type_col = type_idx + model.columnOffset()
            self.assertEqual(model.data(model.index(0, type_col), Qt.DisplayRole), "Folder")
            self.assertEqual(model.data(model.index(1, type_col), Qt.DisplayRole), "Config")
            self.assertEqual(model.data(model.index(2, type_col), Qt.DisplayRole), "Point Cloud")
            self.assertEqual(model.data(model.index(3, type_col), Qt.DisplayRole), "Document")
            self.assertEqual(model.data(model.index(4, type_col), Qt.DisplayRole), "Image")
            self.assertEqual(model.data(model.index(5, type_col), Qt.DisplayRole), "Log")
            for row in range(model.rowCount()):
                shown = str(model.data(model.index(row, type_col), Qt.DisplayRole))
                self.assertIsNone(_CJK_RE.search(shown), f"Chinese type cell at row {row}: {shown!r}")

            # Enum display labels are localised while business itemData stays unchanged
            expected_labels = {
                "status": ["Keep unchanged", "ready", "processing", "warning", "error", "archived"],
                "priority": ["Keep unchanged", "1", "2", "3", "4", "5"],
                "readonly": ["Keep unchanged", "True", "False"],
            }
            expected_data = {
                "status": ["", "ready", "processing", "warning", "error", "archived"],
                "priority": ["", "1", "2", "3", "4", "5"],
                "readonly": ["", "true", "false"],
            }
            for field_key, labels in expected_labels.items():
                combo = page.batchForm.fieldWidget(field_key)
                self.assertEqual([combo.itemText(i) for i in range(combo.count())], labels)
                self.assertEqual([combo.itemData(i) for i in range(combo.count())], expected_data[field_key])
                self.assertEqual(combo.itemData(0), "")

            # Visible form field labels and notes placeholder match translated accessibleName
            en_field_labels = {
                "status": "Status",
                "owner": "Owner",
                "priority": "Priority",
                "readonly": "Read-only",
                "notes": "Batch Notes",
            }
            for field_key, expected in en_field_labels.items():
                self.assertEqual(self._field_label(page, field_key).text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(page.batchForm.fieldWidget("notes").placeholderText(), "Optional batch note")

            # Pager, search and status filter placeholders have no Chinese
            self.assertIsNone(_CJK_RE.search(page.searchEdit.placeholderText()))
            self.assertIsNone(_CJK_RE.search(page.statusFilter.placeholderText()))
            self.assertIsNone(_CJK_RE.search(page.pager.jumpEdit.placeholderText()))

            # No visible label/button text carries Chinese (language toggle intentionally names 中文)
            for cls in (QLabel, QAbstractButton):
                for widget in page.findChildren(cls):
                    if widget is page.langButton or not widget.isVisible():
                        continue
                    text = widget.text() if hasattr(widget, "text") and callable(widget.text) else ""
                    if text:
                        self.assertIsNone(
                            _CJK_RE.search(text),
                            f"Visible Chinese in en_US page at "
                            f"{widget.objectName() or cls.__name__}: {text!r}",
                        )
            self.assertEqual(page.langButton.text(), "中文")

            # Underlying business data keeps Chinese source values (display/value split)
            self.assertEqual(source.getRecordById(1)["type_label"], "文件夹")
            self.assertEqual(model.recordById(1)["type_label"], "文件夹")
        finally:
            self._dispose_page(page)

        zh_page, zh_source = self._make_page(
            language="zh_CN", size=(960, 680), total_rows=500, page_size=50
        )
        try:
            self.assertEqual(zh_page.language(), "zh_CN")
            self.assertEqual(zh_page.locale().name(), "zh_CN")
            for field_key in ("status", "priority", "readonly"):
                combo = zh_page.batchForm.fieldWidget(field_key)
                self.assertEqual(combo.itemText(0), "保持不变")
                self.assertEqual(combo.itemData(0), "")
            zh_field_labels = {
                "status": "状态",
                "owner": "负责人",
                "priority": "优先级",
                "readonly": "只读",
                "notes": "批量备注",
            }
            for field_key, expected in zh_field_labels.items():
                self.assertEqual(self._field_label(zh_page, field_key).text(), expected)
                self.assertEqual(zh_page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(zh_page.batchForm.fieldWidget("notes").placeholderText(), "可选批量备注")
            self.assertEqual(
                zh_page.batchForm.fieldWidget("owner").placeholderText(),
                "lidar-team / qa / ...",
            )
            self.assertEqual(
                [col.title for col in zh_page.grid.columns()][:4],
                ["ID", "名称", "类型", "状态"],
            )
            self.assertEqual(zh_page.grid._selectionSummaryLabel.text(), "已勾选 0 项 · 已选中 0 项")
            self.assertEqual(zh_page.grid._countSummaryLabel.text(), "共 50 条")
            zh_model = zh_page.grid.sourceModel()
            zh_type_idx = next(i for i, col in enumerate(zh_page.grid.columns()) if col.key == "type_label")
            self.assertEqual(
                zh_model.data(zh_model.index(0, zh_type_idx + zh_model.columnOffset()), Qt.DisplayRole),
                "文件夹",
            )
            self.assertEqual(zh_source.getRecordById(1)["type_label"], "文件夹")
        finally:
            self._dispose_page(zh_page)

    def test_default_language_stays_chinese_under_non_chinese_system_locale(self):
        orig_locale = QLocale()
        QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        page = None
        try:
            page = FilterBatchEditPage(totalRows=50, pageSize=10, autoFetch=False)
            page.resize(960, 680)
            page.show()
            _flush()
            self.assertEqual(page.language(), "zh_CN")
            self.assertEqual(page.locale().name(), "zh_CN")
            self.assertEqual(page.batchForm.fieldWidget("status").itemText(0), "保持不变")
            self.assertEqual(self._field_label(page, "status").text(), "状态")
            self.assertEqual(self._field_label(page, "notes").text(), "批量备注")
            self.assertEqual(page.batchForm.fieldWidget("notes").placeholderText(), "可选批量备注")
            self.assertEqual(page.grid._selectionSummaryLabel.text(), "已勾选 0 项 · 已选中 0 项")
            self.assertEqual(page.grid._countSummaryLabel.text(), "共 0 条")
            self.assertEqual(page.grid.columns()[1].title, "名称")
        finally:
            if page is not None:
                self._dispose_page(page)
            QLocale.setDefault(orig_locale)
            _flush()

    # ------------------------------------------------------------------
    # 6. Live language switch preserves state and does not re-query
    # ------------------------------------------------------------------
    def test_language_switch_preserves_values_draft_undo_selection_focus_without_requery(self):
        page, source = self._make_page(language="zh_CN", size=(960, 680), total_rows=100, page_size=20)
        try:
            row_id = page.controller.model().rowIdAt(0)
            orig_record = dict(source.getRecordById(row_id))
            page.controller.model().setRowChecked(row_id, True)
            page.batchForm.setValue("status", "warning")
            page.batchForm.setValue("owner", "draft-team")
            page.batchForm.setValue("priority", "4")
            page.batchForm.setValue("readonly", "false")
            page.batchForm.setValue("notes", "keep-note")
            _flush()

            res = page.submitBatchEdit()
            _flush()
            self.assertTrue(res.ok)
            self.assertEqual(source.backendWriteCount, 1)
            self.assertEqual(len(page._batchUndoStack), 1)
            self.assertIsNotNone(page._activeIdempotencyKey)

            view = page.grid.view()
            view.selectRow(1)
            _flush()
            owner_w = page.batchForm.fieldWidget("owner")
            notes_w = page.batchForm.fieldWidget("notes")
            field_label_widgets = {
                field_key: self._field_label(page, field_key)
                for field_key in ("status", "owner", "priority", "readonly", "notes")
            }
            owner_w.setFocus()
            _flush()
            self.assertTrue(owner_w.hasFocus())
            self.assertEqual(notes_w.placeholderText(), "可选批量备注")

            combos_before = {}
            for field_key in ("status", "priority", "readonly"):
                combo = page.batchForm.fieldWidget(field_key)
                combos_before[field_key] = {
                    "labels": [combo.itemText(i) for i in range(combo.count())],
                    "data": [combo.itemData(i) for i in range(combo.count())],
                    "index": combo.currentIndex(),
                    "current_data": combo.currentData(),
                    "current_text": combo.currentText(),
                }
            values_before = page.batchForm.values()
            key_before = page._activeIdempotencyKey
            checked_before = page.controller.model().crossPageCheckedIds()
            selected_before = page.grid.selectedRowIds()
            current_before = page.grid.currentRowId()
            status_before = page.lastStatusMessage()
            req_before = source.requestCount
            ctrl_req_before = page.controller.requestCount
            async_before = source.asyncFetchCount
            writes_before = source.backendWriteCount

            page.setLanguage("en_US")
            _flush()

            # Display refreshed to English
            self.assertEqual(page.language(), "en_US")
            self.assertEqual(page.locale().name(), "en_US")
            self.assertEqual(page.grid._selectionSummaryLabel.text(), "Checked 1 · Selected 1")
            self.assertEqual(page.grid._countSummaryLabel.text(), "20 rows")
            self.assertEqual([col.title for col in page.grid.columns()][1:4], ["Name", "Type", "Status"])
            self.assertEqual(page.langButton.text(), "中文")
            en_expected = {
                "status": "Status",
                "owner": "Owner",
                "priority": "Priority",
                "readonly": "Read-only",
                "notes": "Batch Notes",
            }
            for field_key, expected in en_expected.items():
                self.assertIs(self._field_label(page, field_key), field_label_widgets[field_key])
                self.assertEqual(field_label_widgets[field_key].text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(notes_w.placeholderText(), "Optional batch note")
            self.assertIs(page.batchForm.fieldWidget("owner"), owner_w)
            self.assertIs(page.batchForm.fieldWidget("notes"), notes_w)

            # Business values, drafts, dirty/idempotency state and undo stack preserved
            self.assertEqual(page.batchForm.values(), values_before)
            self.assertEqual(page._activeIdempotencyKey, key_before)
            self.assertEqual(len(page._batchUndoStack), 1)
            self.assertTrue(page.undoBtn.isEnabled())
            self.assertEqual(owner_w.text(), "draft-team")
            self.assertEqual(notes_w.text(), "keep-note")
            self.assertEqual(page.lastStatusMessage(), status_before)
            for field_key, before in combos_before.items():
                combo = page.batchForm.fieldWidget(field_key)
                self.assertEqual([combo.itemData(i) for i in range(combo.count())], before["data"])
                self.assertEqual(combo.currentIndex(), before["index"])
                self.assertEqual(combo.currentData(), before["current_data"])
                self.assertEqual(combo.currentText(), before["current_text"])
                self.assertEqual(combo.itemText(0), "Keep unchanged")

            # Selection, current row and focus preserved
            self.assertEqual(page.controller.model().crossPageCheckedIds(), checked_before)
            self.assertEqual(page.grid.selectedRowIds(), selected_before)
            self.assertEqual(page.grid.currentRowId(), current_before)
            self.assertIs(QApplication.focusWidget(), owner_w)
            self.assertTrue(owner_w.hasFocus())

            # No query was re-issued and no extra backend write happened
            self.assertEqual(source.requestCount, req_before)
            self.assertEqual(page.controller.requestCount, ctrl_req_before)
            self.assertEqual(source.asyncFetchCount, async_before)
            self.assertEqual(source.backendWriteCount, writes_before)

            # Type cells now display English without altering stored business values
            model = page.grid.sourceModel()
            columns = page.grid.columns()
            type_idx = next(i for i, col in enumerate(columns) if col.key == "type_label")
            self.assertEqual(
                model.data(model.index(0, type_idx + model.columnOffset()), Qt.DisplayRole),
                "Folder",
            )
            self.assertEqual(model.recordById(row_id)["type_label"], "文件夹")

            # Switch back to zh_CN: still preserves everything, no re-query
            page.setLanguage("zh_CN")
            _flush()
            self.assertEqual(page.language(), "zh_CN")
            self.assertEqual(page.locale().name(), "zh_CN")
            self.assertEqual(page.grid._selectionSummaryLabel.text(), "已勾选 1 项 · 已选中 1 项")
            self.assertEqual(page.grid._countSummaryLabel.text(), "共 20 条")
            self.assertEqual([col.title for col in page.grid.columns()][1:4], ["名称", "类型", "状态"])
            self.assertEqual(page.batchForm.values(), values_before)
            self.assertEqual(page.batchForm.fieldWidget("status").itemText(0), "保持不变")
            zh_expected = {
                "status": "状态",
                "owner": "负责人",
                "priority": "优先级",
                "readonly": "只读",
                "notes": "批量备注",
            }
            for field_key, expected in zh_expected.items():
                self.assertIs(self._field_label(page, field_key), field_label_widgets[field_key])
                self.assertEqual(field_label_widgets[field_key].text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(notes_w.placeholderText(), "可选批量备注")
            self.assertIs(page.batchForm.fieldWidget("owner"), owner_w)
            self.assertIs(page.batchForm.fieldWidget("notes"), notes_w)
            self.assertEqual(page._activeIdempotencyKey, key_before)
            self.assertEqual(page.controller.model().crossPageCheckedIds(), checked_before)
            self.assertEqual(page.grid.selectedRowIds(), selected_before)
            self.assertEqual(page.grid.currentRowId(), current_before)
            self.assertIs(QApplication.focusWidget(), owner_w)
            self.assertEqual(source.requestCount, req_before)
            self.assertEqual(page.controller.requestCount, ctrl_req_before)
            self.assertEqual(source.backendWriteCount, writes_before)

            # Undo still works after language switches and restores business data
            restored = page.undoLastBatch()
            _flush()
            self.assertEqual(restored, 1)
            after_undo = source.getRecordById(row_id)
            for key in ("status", "owner", "priority", "readonly", "notes"):
                self.assertEqual(after_undo[key], orig_record[key])
            self.assertFalse(page.undoBtn.isEnabled())
        finally:
            self._dispose_page(page)

    def test_form_field_labels_and_notes_placeholder_localize_both_directions(self):
        page, source = self._make_page(language="en_US", size=(960, 680), total_rows=50, page_size=20)
        try:
            fields = ("status", "owner", "priority", "readonly", "notes")
            en_expected = ("Status", "Owner", "Priority", "Read-only", "Batch Notes")
            zh_expected = ("状态", "负责人", "优先级", "只读", "批量备注")
            label_widgets = {field_key: self._field_label(page, field_key) for field_key in fields}
            notes_w = page.batchForm.fieldWidget("notes")
            status_w = page.batchForm.fieldWidget("status")
            notes_w.setText("draft-note")
            page.batchForm.setValue("status", "warning")
            _flush()
            values_before = page.batchForm.values()
            req_before = source.requestCount
            self.assertEqual(notes_w.placeholderText(), "Optional batch note")
            for field_key, expected in zip(fields, en_expected):
                self.assertEqual(label_widgets[field_key].text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)

            page.setLanguage("zh_CN")
            _flush()
            self.assertEqual(notes_w.placeholderText(), "可选批量备注")
            for field_key, expected in zip(fields, zh_expected):
                self.assertIs(self._field_label(page, field_key), label_widgets[field_key])
                self.assertEqual(label_widgets[field_key].text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(page.batchForm.values(), values_before)
            self.assertEqual(notes_w.text(), "draft-note")
            self.assertEqual(source.requestCount, req_before)

            page.setLanguage("en_US")
            _flush()
            self.assertEqual(notes_w.placeholderText(), "Optional batch note")
            for field_key, expected in zip(fields, en_expected):
                self.assertIs(self._field_label(page, field_key), label_widgets[field_key])
                self.assertEqual(label_widgets[field_key].text(), expected)
                self.assertEqual(page.batchForm.fieldWidget(field_key).accessibleName(), expected)
            self.assertEqual(page.batchForm.values(), values_before)
            self.assertEqual(notes_w.text(), "draft-note")
            self.assertEqual(source.requestCount, req_before)
            self.assertIs(page.batchForm.fieldWidget("notes"), notes_w)
            self.assertIs(page.batchForm.fieldWidget("status"), status_w)
        finally:
            self._dispose_page(page)

    def test_data_grid_footer_localizes_on_locale_change(self):
        parent = QWidget()
        grid = FluentDataGrid(
            columns=[DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER)],
            records=[{"id": 1}, {"id": 2}],
            checkable=True,
            showToolbar=True,
            parent=parent,
        )
        try:
            grid.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            _flush()
            self.assertEqual(grid._selectionSummaryLabel.text(), "已勾选 0 项 · 已选中 0 项")
            self.assertEqual(grid._countSummaryLabel.text(), "共 2 条")
            self.assertEqual(grid._selectionSummaryLabel.accessibleName(), "已选数量")
            self.assertEqual(grid._countSummaryLabel.accessibleName(), "记录数量")

            grid.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
            _flush()
            self.assertEqual(grid._selectionSummaryLabel.text(), "Checked 0 · Selected 0")
            self.assertEqual(grid._countSummaryLabel.text(), "2 rows")
            self.assertEqual(grid._selectionSummaryLabel.accessibleName(), "Selection summary")
            self.assertEqual(grid._countSummaryLabel.accessibleName(), "Record count")

            grid.setRowChecked(1, True)
            _flush()
            self.assertEqual(grid._selectionSummaryLabel.text(), "Checked 1 · Selected 0")

            grid.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            _flush()
            self.assertEqual(grid._selectionSummaryLabel.text(), "已勾选 1 项 · 已选中 0 项")
        finally:
            grid.deleteLater()
            parent.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
