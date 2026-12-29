# coding:utf-8
"""Unit tests for M26.4 reusable layout/hit-test/clipping/contrast/keyboard audit harness
and documentation integrity."""

from __future__ import annotations

import os
from pathlib import Path
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QWidget,
)

from scripts.m17_devtools import run_docs_check
from scripts.verify_m26_a11y_layout import (
    check_accessible_names,
    check_hit_targets,
    check_tab_and_esc,
    check_text_clipping,
    check_wcag_contrasts,
    find_sibling_overlaps,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
GUIDE_PATH = REPO_ROOT / "docs" / "设计文档" / "读屏与键盘手工验收脚本.md"


def _flush(app: QApplication) -> None:
    app.processEvents()


class TestM26A11yAuditHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_host(self, w: int = 320, h: int = 200) -> QWidget:
        host = QWidget()
        host.resize(w, h)
        host.show()
        _flush(self.app)
        return host

    def _close(self, widget: QWidget) -> None:
        widget.close()
        widget.deleteLater()
        _flush(self.app)

    def test_find_sibling_overlaps_detects_and_passes_clean_layout(self):
        # 1. Clean non-overlapping layout (with hidden overlapping button ignored)
        clean = self._make_host(320, 120)
        try:
            lay = QHBoxLayout(clean)
            b1 = QPushButton("One", clean)
            b2 = QPushButton("Two", clean)
            lay.addWidget(b1)
            lay.addWidget(b2)
            hidden_btn = QPushButton("Hidden", clean)
            hidden_btn.setGeometry(b1.geometry())
            hidden_btn.hide()
            _flush(self.app)

            self.assertEqual(find_sibling_overlaps(clean), [])
            # Parent-child containment must not be flagged as overlap
            self.assertEqual(find_sibling_overlaps(clean, widgets=[clean, b1, b2]), [])
        finally:
            self._close(clean)

        # 1b. Controls inside a QScrollArea must still be collected; scrolled-off items ignored
        from PySide6.QtWidgets import QScrollArea

        scroll_host = self._make_host(260, 100)
        try:
            area = QScrollArea(scroll_host)
            area.setWidgetResizable(True)
            area.setGeometry(0, 0, 260, 80)
            inner = QWidget()
            top_a = QPushButton("Top A", inner)
            top_b = QPushButton("Top B", inner)
            top_a.setGeometry(10, 5, 100, 30)
            top_b.setGeometry(10, 40, 100, 30)
            # Offscreen overlapping pair positioned far below the viewport
            off_a = QPushButton("Off A", inner)
            off_b = QPushButton("Off B", inner)
            off_a.setGeometry(10, 400, 100, 30)
            off_b.setGeometry(20, 405, 100, 30)
            inner.setMinimumHeight(500)
            area.setWidget(inner)
            area.show()
            _flush(self.app)

            self.assertEqual(find_sibling_overlaps(scroll_host), [])
            # Visible overlap inside QScrollArea viewport IS detected
            top_b.setGeometry(20, 10, 100, 30)
            top_b.raise_()
            _flush(self.app)
            self.assertEqual(len(find_sibling_overlaps(scroll_host)), 1)
        finally:
            self._close(scroll_host)

        # 2. Intentionally overlapping siblings must be detected
        dirty = self._make_host(320, 120)
        try:
            a = QPushButton("Alpha", dirty)
            b = QPushButton("Beta", dirty)
            a.setGeometry(10, 10, 120, 36)
            b.setGeometry(80, 20, 120, 36)
            a.show()
            b.show()
            _flush(self.app)

            overlaps = find_sibling_overlaps(dirty, widgets=[a, b])
            self.assertEqual(len(overlaps), 1)
            self.assertGreaterEqual(overlaps[0]["intersection"][2], 2)
            self.assertGreaterEqual(overlaps[0]["intersection"][3], 2)
        finally:
            self._close(dirty)

    def test_check_hit_targets_detects_overlay_and_passes_unobstructed(self):
        host = self._make_host(300, 120)
        try:
            btn = QPushButton("Action", host)
            btn.setGeometry(20, 20, 120, 36)
            btn.show()
            _flush(self.app)

            # Unobstructed passes
            self.assertEqual(check_hit_targets(host, [btn]), [])

            # Sibling overlay covering center fails
            overlay = QFrame(host)
            overlay.setObjectName("blocker")
            overlay.setGeometry(20, 20, 120, 36)
            overlay.raise_()
            overlay.show()
            _flush(self.app)

            failures = check_hit_targets(host, [btn])
            self.assertEqual(len(failures), 1)
            self.assertEqual(failures[0]["reason"], "obstructed")
            self.assertIn("blocker", str(failures[0]["hit"]))
        finally:
            self._close(host)

    def test_check_text_clipping_detects_squashed_and_passes_sized_button(self):
        host = self._make_host(300, 120)
        try:
            btn = QPushButton("Run Preflight Check", host)
            btn.setGeometry(10, 10, 40, 32)
            btn.show()
            _flush(self.app)

            clipped = check_text_clipping([btn])
            self.assertEqual(len(clipped), 1)
            self.assertEqual(clipped[0]["text"], "Run Preflight Check")
            self.assertGreater(clipped[0]["deficit"], 0)

            hint_w = btn.sizeHint().width()
            btn.resize(hint_w + 8, 32)
            _flush(self.app)
            self.assertEqual(check_text_clipping([btn]), [])
        finally:
            self._close(host)

        # Adaptive RoundTabBar: intentionally elided inactive tabs with full tooltip/a11y
        # and overflow menu pass, while a manually squashed active tab is still flagged.
        from qfluentwidgets.components.widgets.views_tabs import RoundTabBar

        tab_host = self._make_host(320, 80)
        try:
            bar = RoundTabBar(tab_host)
            bar.setGeometry(0, 0, 320, 48)
            bar.addTab("t1", "Export Report - Summary View")
            bar.addTab("t2", "Export Report - Detail View")
            bar.addTab("t3", "Export Report - Audit Trail")
            bar.setCurrentIndex(0)
            bar.show()
            _flush(self.app)

            self.assertEqual(check_text_clipping(list(bar.items)), [])
            active_tab = bar.items[0]
            active_tab.setFixedWidth(48)
            _flush(self.app)
            self.assertEqual(len(check_text_clipping([active_tab])), 1)
        finally:
            self._close(tab_host)

    def test_check_accessible_names(self):
        host = self._make_host(300, 120)
        try:
            unnamed = QLineEdit(host)
            unnamed.setGeometry(10, 10, 120, 30)
            unnamed.show()
            named = QLineEdit(host)
            named.setGeometry(10, 50, 120, 30)
            named.setAccessibleName("Search input")
            named.show()
            _flush(self.app)

            missing = check_accessible_names([unnamed, named])
            self.assertEqual(len(missing), 1)
            self.assertEqual(missing[0]["widgetClass"], "QLineEdit")
        finally:
            self._close(host)

    def test_check_wcag_contrasts_light_dark_and_high_contrast(self):
        host = self._make_host(240, 120)
        try:
            report = check_wcag_contrasts(host)
            self.assertIn("light", report["modes"])
            self.assertIn("dark", report["modes"])
            self.assertIn("high_contrast_light", report["modes"])
            self.assertIn("high_contrast_dark", report["modes"])
            for mode_key in ("light", "dark", "high_contrast_light", "high_contrast_dark"):
                checks = {c["id"]: c for c in report["modes"][mode_key]["checks"]}
                self.assertGreaterEqual(
                    checks["body_on_surface"]["ratio"],
                    4.5,
                    f"{mode_key} body_on_surface failed: {checks['body_on_surface']}",
                )
                self.assertGreaterEqual(
                    checks["accent_on_surface"]["ratio"],
                    3.0,
                    f"{mode_key} accent_on_surface failed: {checks['accent_on_surface']}",
                )
                self.assertGreaterEqual(
                    checks["text_on_accent"]["ratio"],
                    3.0,
                    f"{mode_key} text_on_accent failed: {checks['text_on_accent']}",
                )
            self.assertTrue(report["ok"], f"WCAG failures: {report['failures']}")
        finally:
            self._close(host)

    def test_check_tab_and_esc_focus_chain(self):
        host = self._make_host(360, 120)
        try:
            lay = QHBoxLayout(host)
            e1 = QLineEdit(host)
            e1.setObjectName("field1")
            b1 = QPushButton("Apply", host)
            b1.setObjectName("btnApply")
            b2 = QPushButton("Cancel", host)
            b2.setObjectName("btnCancel")
            for w in (e1, b1, b2):
                w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                lay.addWidget(w)
            _flush(self.app)

            res = check_tab_and_esc(host, e1)
            self.assertTrue(res["ok"], f"Tab/Esc failed: {res}")
            self.assertGreaterEqual(res["visitedCount"], 3)
            self.assertFalse(res["trapped"])
            self.assertTrue(res["popupClosed"])
        finally:
            self._close(host)

    def test_manual_verification_guide_and_docs_check(self):
        self.assertTrue(GUIDE_PATH.is_file(), f"Missing guide: {GUIDE_PATH}")
        text = GUIDE_PATH.read_text(encoding="utf-8")
        for keyword in (
            "Narrator",
            "NVDA",
            "640",
            "960",
            "320",
            "RoundTabBar",
            "RangeSlider",
            "PinBox",
            "Esc",
        ):
            self.assertIn(keyword, text, f"Guide missing keyword: {keyword}")

        # Verify all relative markdown links inside the guide resolve to existing files
        import re

        link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
        for target in link_re.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (GUIDE_PATH.parent / target).resolve()
            self.assertTrue(resolved.exists(), f"Broken link in guide: {target} -> {resolved}")

        docs_res = run_docs_check()
        self.assertEqual(docs_res.get("brokenLinkCount"), 0, f"docs-check broken links: {docs_res}")
        self.assertTrue(docs_res.get("ok"), f"docs-check failed: {docs_res}")


if __name__ == "__main__":
    unittest.main()
