# coding:utf-8
"""M26.2 adaptive layout, overlap, hit-test, keyboard/Esc, a11y, and WCAG regressions for DropImportPipeline."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QLocale, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from examples.app_workflows.drop_import_pipeline_app import (
    DropImportPipelineWindow,
    PipelinePhase,
)
from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.design_tokens import SemanticColor, semanticColor
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    is_high_contrast,
    surface_spec,
)
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.common.theme_a11y import contrast_ratio


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush():
    app = _get_app()
    app.sendPostedEvents()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def _mapped_rect(widget: QWidget, ancestor: QWidget) -> QRect:
    tl = widget.mapTo(ancestor, widget.rect().topLeft())
    return QRect(tl, widget.size())


class TestM26DropImportLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._orig_theme = qconfig.themeMode.value
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = self._tmpdir.name
        self._windows = []

    def tearDown(self):
        for w in self._windows:
            if isValid(w):
                w.close()
                w.deleteLater()
        self._windows.clear()
        setTheme(self._orig_theme)
        _flush()
        self._tmpdir.cleanup()

    def _make_window(self, locale: QLocale, theme: Theme, material: str, width: int, height: int):
        setTheme(theme)
        win = DropImportPipelineWindow(locale=locale)
        win.setProperty("fluentMaterial", material)
        win.resize(width, height)
        win.show()
        _flush()
        _flush()
        self._windows.append(win)
        return win

    def _make_file(self, name: str, content: bytes = b"hello") -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(content)
        return os.path.normpath(path)

    def _visible_interactive_controls(self, page):
        controls = [
            ("localeButton", page.localeButton),
            ("drop.browseButton", page.dropWidget.browseButton),
            ("preflightButton", page.preflightButton),
            ("startButton", page.startButton),
            ("cancelButton", page.cancelButton),
            ("retryButton", page.retryButton),
            ("clearButton", page.clearButton),
            ("faultToggleButton", page.faultToggleButton),
            ("faultPartialCheck", page.faultPartialCheck),
            ("faultSlowCheck", page.faultSlowCheck),
            ("deliverStaleButton", page.deliverStaleButton),
            ("idempotencyEdit", page.idempotencyEdit),
            ("resultTable", page.resultTable),
        ]
        return [(name, w) for name, w in controls if w.isVisible()]

    # ------------------------------------------------------------------
    # 1. Minimum size hints <= 640 in BOTH en_US and zh_CN
    # ------------------------------------------------------------------
    def test_minimum_size_hints_fit_640_bilingual(self):
        for lang_name, locale in (
            ("en_US", QLocale(QLocale.English, QLocale.UnitedStates)),
            ("zh_CN", QLocale(QLocale.Chinese, QLocale.China)),
        ):
            with self.subTest(locale=lang_name):
                win = self._make_window(locale, Theme.LIGHT, "solid", 640, 520)
                page = win.page
                self.assertLessEqual(win.minimumSizeHint().width(), 640)
                self.assertLessEqual(page.minimumSizeHint().width(), 640)
                self.assertLessEqual(page.contentWidget.minimumSizeHint().width(), 640)
                self.assertEqual(win.minimumSize().width(), 640)
                self.assertEqual(win.minimumSize().height(), 520)

    # ------------------------------------------------------------------
    # 2. Zero overlap, zero clipped text, hit-test ownership, and heights
    # ------------------------------------------------------------------
    def test_responsive_layout_matrix_no_overlap_no_clipping_and_hittest(self):
        locales = (
            ("en_US", QLocale(QLocale.English, QLocale.UnitedStates)),
            ("zh_CN", QLocale(QLocale.Chinese, QLocale.China)),
        )
        modes = (
            ("light", Theme.LIGHT, "solid"),
            ("dark", Theme.DARK, "solid"),
            ("hc_light", Theme.LIGHT, "high_contrast"),
            ("hc_dark", Theme.DARK, "high_contrast"),
        )
        sizes = ((640, 520), (980, 720))

        for lang_name, locale in locales:
            for mode_name, theme, material in modes:
                for width, height in sizes:
                    for expanded in (False, True) if width == 640 else (True,):
                        with self.subTest(locale=lang_name, mode=mode_name, size=(width, height), expanded=expanded):
                            win = self._make_window(locale, theme, material, width, height)
                            page = win.page
                            if width == 640 and not expanded:
                                self.assertFalse(page.isDiagnosticsExpanded())
                            elif width == 980:
                                self.assertTrue(page.isDiagnosticsExpanded())
                            if page.isDiagnosticsExpanded() != expanded:
                                page.setDiagnosticsExpanded(expanded)
                                _flush()

                            content = page.contentWidget
                            controls = self._visible_interactive_controls(page)
                            rects = [(name, w, _mapped_rect(w, content)) for name, w in controls]

                            # No pairwise overlap among visible interactive sibling controls.
                            for i in range(len(rects)):
                                n1, _w1, r1 = rects[i]
                                for j in range(i + 1, len(rects)):
                                    n2, _w2, r2 = rects[j]
                                    self.assertFalse(
                                        r1.intersects(r2),
                                        f"Overlap between {n1} {r1} and {n2} {r2}",
                                    )

                            # Explicit browseButton vs action toolbar check.
                            browse_r = _mapped_rect(page.dropWidget.browseButton, content)
                            for btn_name, btn in (
                                ("preflightButton", page.preflightButton),
                                ("startButton", page.startButton),
                                ("cancelButton", page.cancelButton),
                                ("retryButton", page.retryButton),
                                ("clearButton", page.clearButton),
                            ):
                                btn_r = _mapped_rect(btn, content)
                                self.assertFalse(
                                    browse_r.intersects(btn_r),
                                    f"drop.browseButton {browse_r} overlaps {btn_name} {btn_r}",
                                )

                            # Zero clipped button text & no horizontal overflow past content width.
                            max_right = content.width()
                            for name, btn in (
                                ("localeButton", page.localeButton),
                                ("drop.browseButton", page.dropWidget.browseButton),
                                ("preflightButton", page.preflightButton),
                                ("startButton", page.startButton),
                                ("cancelButton", page.cancelButton),
                                ("retryButton", page.retryButton),
                                ("clearButton", page.clearButton),
                                ("faultToggleButton", page.faultToggleButton),
                                ("deliverStaleButton", page.deliverStaleButton),
                            ):
                                if not btn.isVisible():
                                    continue
                                self.assertGreaterEqual(
                                    btn.width(),
                                    btn.sizeHint().width(),
                                    f"{name} clipped: width={btn.width()} < sizeHint={btn.sizeHint().width()}",
                                )
                                br = _mapped_rect(btn, content)
                                self.assertLessEqual(
                                    br.right(),
                                    max_right,
                                    f"{name} overflows content right ({br.right()} > {max_right})",
                                )

                            # Hit-test ownership for every visible action button inside contentWidget.
                            for name, btn in (
                                ("preflightButton", page.preflightButton),
                                ("startButton", page.startButton),
                                ("cancelButton", page.cancelButton),
                                ("retryButton", page.retryButton),
                                ("clearButton", page.clearButton),
                                ("faultToggleButton", page.faultToggleButton),
                            ):
                                center_in_content = btn.mapTo(content, btn.rect().center())
                                hit = content.childAt(center_in_content)
                                self.assertIsNotNone(hit, f"No childAt hit for {name} at {center_in_content}")
                                self.assertTrue(
                                    hit is btn or btn.isAncestorOf(hit),
                                    f"Hit-test mismatch for {name}: hit={hit}",
                                )

                            # Neither dropWidget nor stateView is vertically squashed.
                            self.assertGreaterEqual(page.dropWidget.height(), 138)
                            self.assertGreaterEqual(page.stateView.height(), 140)
                            self.assertGreaterEqual(page.stateView.height(), 170)

                            # ScrollArea never enables horizontal scrolling.
                            self.assertEqual(page.scrollArea.horizontalScrollBarPolicy(), Qt.ScrollBarAlwaysOff)

                            # Idle startButton never collides "Start Import" with "0%".
                            self.assertFalse(page.startButton.isProgressTextVisible())
                            self.assertNotIn("0%", page.startButton.text())
                            self.assertNotIn("Start Import0%", page.startButton.text())

                            # Escaped ampersand renders cleanly as literal '&' in EN.
                            if lang_name == "en_US":
                                self.assertEqual(page.faultToggleButton.text(), "Diagnostics && Faults")
                            else:
                                self.assertEqual(page.faultToggleButton.text(), "故障注入与诊断")

                            win.close()
                            win.deleteLater()
                            _flush()

    # ------------------------------------------------------------------
    # 3. Start button active progress text never collides with label
    # ------------------------------------------------------------------
    def test_start_button_progress_text_spacing_while_running(self):
        win = self._make_window(QLocale(QLocale.English, QLocale.UnitedStates), Theme.LIGHT, "solid", 640, 520)
        page = win.page
        f1 = self._make_file("a.csv", b"1")
        f2 = self._make_file("b.csv", b"2")
        page.stagePaths([f1, f2])
        self.assertTrue(page.runPreflight())
        page.setHoldImportResponse(True)
        self.assertTrue(page.startImport())
        _flush()

        self.assertFalse(page.startButton.isProgressTextVisible())
        self.assertEqual(page.startButton.text(), "Start Import 0%")
        self.assertGreaterEqual(page.startButton.width(), page.startButton.sizeHint().width())

        self.assertTrue(page.deliverNextDeferredCallback())
        _flush()
        self.assertEqual(page.startButton.text(), "Start Import 50%")
        self.assertGreaterEqual(page.startButton.width(), page.startButton.sizeHint().width())

        page.setLanguage("zh_CN")
        _flush()
        self.assertEqual(page.startButton.text(), "开始导入 50%")
        self.assertGreaterEqual(page.startButton.width(), page.startButton.sizeHint().width())

    # ------------------------------------------------------------------
    # 4. Keyboard Tab order, Escape cancel & focus return, accessibleNames
    # ------------------------------------------------------------------
    def test_keyboard_tab_order_escape_focus_return_and_a11y_names(self):
        for lang_name, locale in (
            ("en_US", QLocale(QLocale.English, QLocale.UnitedStates)),
            ("zh_CN", QLocale(QLocale.Chinese, QLocale.China)),
        ):
            with self.subTest(locale=lang_name):
                win = self._make_window(locale, Theme.LIGHT, "solid", 640, 520)
                page = win.page
                page.setDiagnosticsExpanded(True)
                _flush()

                named_controls = [
                    page.localeButton,
                    page.dropWidget,
                    page.dropWidget.browseButton,
                    page.preflightButton,
                    page.startButton,
                    page.cancelButton,
                    page.retryButton,
                    page.clearButton,
                    page.faultToggleButton,
                    page.faultPartialCheck,
                    page.faultSlowCheck,
                    page.deliverStaleButton,
                    page.idempotencyEdit,
                    page.resultTable,
                ]
                for ctrl in named_controls:
                    self.assertTrue(bool(ctrl.accessibleName().strip()), f"Missing accessibleName on {ctrl}")

                # Stage a file so clearButton is enabled and verify Tab chain reaches faultToggleButton.
                f_tab = self._make_file(f"tab_{lang_name}.csv", b"1")
                page.stagePaths([f_tab])
                _flush()
                self.assertTrue(page.clearButton.isEnabled())
                page.clearButton.setFocus()
                _flush()
                self.assertIs(QApplication.focusWidget(), page.clearButton)
                QTest.keyClick(page.clearButton, Qt.Key_Tab)
                _flush()
                self.assertIs(QApplication.focusWidget(), page.faultToggleButton)

                # Collapse when focused inside faultFrame -> focus returns to faultToggleButton.
                page.faultPartialCheck.setFocus()
                _flush()
                page.setDiagnosticsExpanded(False)
                _flush()
                self.assertIs(QApplication.focusWidget(), page.faultToggleButton)

                # Escape from secondary control returns focus cleanly to browseButton or startButton.
                page.faultToggleButton.setFocus()
                _flush()
                QTest.keyClick(page.faultToggleButton, Qt.Key_Escape)
                _flush()
                self.assertIn(QApplication.focusWidget(), (page.dropWidget.browseButton, page.startButton))

                # Escape while run is active cancels and returns focus cleanly.
                f1 = self._make_file(f"esc_{lang_name}.csv", b"1")
                page.stagePaths([f1])
                self.assertTrue(page.runPreflight())
                page.setHoldImportResponse(True)
                self.assertTrue(page.startImport())
                self.assertTrue(page.isRunActive())
                page.cancelButton.setFocus()
                _flush()
                QTest.keyClick(page.cancelButton, Qt.Key_Escape)
                _flush()
                self.assertFalse(page.isRunActive())
                self.assertEqual(page.phase(), PipelinePhase.CANCELLED)
                self.assertIn(QApplication.focusWidget(), (page.startButton, page.dropWidget.browseButton))

                win.close()
                win.deleteLater()
                _flush()

    # ------------------------------------------------------------------
    # 5. WCAG contrast ratios across Light, Dark, and High Contrast
    # ------------------------------------------------------------------
    def test_wcag_contrast_light_dark_and_high_contrast(self):
        modes = (
            ("light", Theme.LIGHT, "solid", False),
            ("dark", Theme.DARK, "solid", False),
            ("hc_light", Theme.LIGHT, "high_contrast", True),
            ("hc_dark", Theme.DARK, "high_contrast", True),
        )
        for mode_name, theme, material, expect_hc in modes:
            with self.subTest(mode=mode_name):
                win = self._make_window(QLocale(QLocale.English, QLocale.UnitedStates), theme, material, 640, 520)
                page = win.page
                self.assertEqual(is_high_contrast(page), expect_hc)

                content_spec = surface_spec(page, SurfaceRole.CONTENT, SurfaceState.NORMAL)
                card_spec = surface_spec(page, SurfaceRole.CARD, SurfaceState.NORMAL)
                page_bg = content_spec.background
                data_bg = semanticColor(SemanticColor.BG_SURFACE, theme, page)

                # Primary body text >= 4.5:1.
                self.assertGreaterEqual(contrast_ratio(content_spec.foreground, page_bg), 4.5)
                # Secondary label text >= 4.5:1.
                fg_sec = content_spec.foreground if expect_hc else semanticColor(SemanticColor.TEXT_SECONDARY, theme, page)
                self.assertGreaterEqual(contrast_ratio(fg_sec, page_bg), 4.5)
                # Semantic status colors used in resultTable >= 4.5:1 (exceeds 3.0:1 accent floor).
                for token in (SemanticColor.ERROR, SemanticColor.SUCCESS, SemanticColor.WARNING):
                    col = semanticColor(token, theme, page)
                    self.assertGreaterEqual(
                        contrast_ratio(col, data_bg),
                        4.5,
                        f"{token} contrast below 4.5 in {mode_name}",
                    )
                    self.assertGreaterEqual(contrast_ratio(col, page_bg), 3.0)
                # High Contrast border contrast >= 4.5:1.
                if expect_hc:
                    self.assertGreaterEqual(contrast_ratio(card_spec.border, card_spec.background), 4.5)

                win.close()
                win.deleteLater()
                _flush()


if __name__ == "__main__":
    unittest.main()
