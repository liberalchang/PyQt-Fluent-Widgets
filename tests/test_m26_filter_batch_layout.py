# coding:utf-8
"""Deterministic QTest regressions for M26.3:
FilterBatchEditPage adaptive layout at 960x680 and 1280x820 across
en_US & zh_CN x Light / Dark / High Contrast, keyboard Escape focus return,
Tab chain reachability, localized accessibleName(), hit-test ownership, and WCAG contrast.
"""

import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from qfluentwidgets import (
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


if __name__ == "__main__":
    unittest.main()
