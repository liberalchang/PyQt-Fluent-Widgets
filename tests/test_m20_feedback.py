# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QLocale, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    clear_surface_cache,
    surface_spec,
)
from qfluentwidgets.common.theme_a11y import (
    audit_widget_accessibility,
    composite_color,
    contrast_ratio,
)
from qfluentwidgets.components.widgets.feedback_notification import (
    IndeterminateProgressToast,
    Pager,
    ProgressInfoBar,
    ProgressToast,
    RoundProgressInfoBar,
    SimpleToastView,
    Toast,
    _bestForeground as notif_best_fg,
)
from qfluentwidgets.components.widgets.feedback_progress import (
    FilledProgressBar,
    IndeterminateProgressPushButton,
    MultiSegmentProgressRing,
    ProgressPushButton,
    RadialGauge,
    RingSegment,
    StepProgressBar,
    StepStatus,
    _bestForeground as prog_best_fg,
)
from qfluentwidgets.components.widgets.info_bar import InfoBarIcon, InfoBarPosition


def _ensure_app():
    return QApplication.instance() or QApplication([])


def _flush():
    app = _ensure_app()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


class TestM20PagerResponsiveAndA11y(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def tearDown(self):
        designTokens.reset()
        qconfig.set(qconfig.themeMode, Theme.LIGHT, save=False)
        clear_surface_cache()
        _flush()

    def _visible_text_items(self, pager: Pager):
        texts = []
        if pager.totalLabel.isVisible():
            texts.append(pager.totalLabel.text())
        for w in pager._pageWidgets:
            if w.isVisible() and hasattr(w, "text"):
                texts.append(w.text())
        return texts

    def test_pager_100_page_46_fits_320px_host_across_densities_and_margins(self):
        configs = [
            (True, False, False),
            (True, True, False),
            (True, True, True),
        ]
        for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(density)
            for margin in (12, 16, 24, 32):
                avail = 320 - 2 * margin
                for show_fl, show_tot, show_jmp in configs:
                    with self.subTest(
                        density=density.value,
                        margin=margin,
                        fl=show_fl,
                        tot=show_tot,
                        jmp=show_jmp,
                    ):
                        host = QWidget()
                        host.resize(320, 120)
                        layout = QVBoxLayout(host)
                        layout.setContentsMargins(margin, 8, margin, 8)
                        pager = Pager(
                            100,
                            parent=host,
                            showFirstLast=show_fl,
                            showTotalText=show_tot,
                            showJumpInput=show_jmp,
                        )
                        pager.setCurrentPage(46)
                        layout.addWidget(pager)
                        host.show()
                        _flush()

                        self.assertLessEqual(
                            pager.width(),
                            avail,
                            f"Pager width {pager.width()} overflowed {avail}px available width",
                        )
                        self.assertTrue(pager.prevButton.isVisible())
                        self.assertTrue(pager.nextButton.isVisible())
                        self.assertTrue(pager.prevButton.isEnabled())
                        self.assertTrue(pager.nextButton.isEnabled())

                        # Every visible child must fit inside pager width without clipping
                        for child in [
                            pager.totalLabel,
                            pager.firstButton,
                            pager.prevButton,
                            *pager._pageWidgets,
                            pager.nextButton,
                            pager.lastButton,
                            pager.jumpEdit,
                        ]:
                            if child.isVisible():
                                g = child.geometry()
                                self.assertGreaterEqual(g.left(), 0)
                                self.assertLessEqual(
                                    g.right(),
                                    pager.width(),
                                    f"Child {child.__class__.__name__}({getattr(child, 'text', lambda: '')()}) "
                                    f"right={g.right()} >= pager.width()={pager.width()}",
                                )

                        # Outer controls must fold when constrained
                        if show_jmp:
                            self.assertFalse(pager.jumpEdit.isVisible())
                        self.assertFalse(pager.firstButton.isVisible())
                        self.assertFalse(pager.lastButton.isVisible())

                        # Current page (46) and total (100) must remain visible
                        visible_texts = " ".join(self._visible_text_items(pager))
                        self.assertIn("46", visible_texts)
                        self.assertIn("100", visible_texts)

                        # Unfolding when widened back to 800px restores outer controls
                        host.resize(800, 120)
                        _flush()
                        if show_fl:
                            self.assertTrue(pager.firstButton.isVisible())
                            self.assertTrue(pager.lastButton.isVisible())
                        if show_jmp:
                            self.assertTrue(pager.jumpEdit.isVisible())

                        host.close()
                        host.deleteLater()
                        _flush()

    def test_pager_keyboard_and_accessible_names_zh_and_en(self):
        host = QWidget()
        host.resize(320, 100)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(16, 8, 16, 8)
        pager = Pager(100, parent=host, showFirstLast=True, showJumpInput=True, showTotalText=True)
        pager.setCurrentPage(46)
        layout.addWidget(pager)
        host.show()
        _flush()

        # Keyboard navigation works even in folded narrow state
        QTest.keyClick(pager, Qt.Key_Right)
        self.assertEqual(pager.currentPage(), 47)
        QTest.keyClick(pager, Qt.Key_Left)
        self.assertEqual(pager.currentPage(), 46)
        QTest.keyClick(pager, Qt.Key_PageDown)
        self.assertEqual(pager.currentPage(), 47)
        QTest.keyClick(pager, Qt.Key_PageUp)
        self.assertEqual(pager.currentPage(), 46)
        QTest.keyClick(pager, Qt.Key_Home)
        self.assertEqual(pager.currentPage(), 1)
        QTest.keyClick(pager, Qt.Key_End)
        self.assertEqual(pager.currentPage(), 100)
        pager.setCurrentPage(46)
        _flush()

        # zh_CN accessible names
        pager.setLocale(QLocale("zh_CN"))
        QApplication.sendEvent(pager, QEvent(QEvent.LocaleChange))
        _flush()
        self.assertEqual(pager.accessibleName(), "分页导航")
        self.assertIn("46", pager.accessibleDescription())
        self.assertIn("100", pager.accessibleDescription())
        self.assertEqual(pager.prevButton.accessibleName(), "上一页")
        self.assertEqual(pager.nextButton.accessibleName(), "下一页")
        self.assertEqual(pager.firstButton.accessibleName(), "第一页")
        self.assertEqual(pager.lastButton.accessibleName(), "最后一页")
        self.assertEqual(pager.jumpEdit.accessibleName(), "跳转到页码")
        zh_issues = [i for i in audit_widget_accessibility(pager) if i.severity == "warning"]
        self.assertEqual(zh_issues, [], f"Unexpected zh_CN a11y warnings: {zh_issues}")

        # en_US accessible names
        pager.setLocale(QLocale("en_US"))
        QApplication.sendEvent(pager, QEvent(QEvent.LocaleChange))
        _flush()
        self.assertEqual(pager.accessibleName(), "Pagination")
        self.assertIn("46", pager.accessibleDescription())
        self.assertIn("100", pager.accessibleDescription())
        self.assertEqual(pager.prevButton.accessibleName(), "Previous page")
        self.assertEqual(pager.nextButton.accessibleName(), "Next page")
        self.assertEqual(pager.firstButton.accessibleName(), "First page")
        self.assertEqual(pager.lastButton.accessibleName(), "Last page")
        self.assertEqual(pager.jumpEdit.accessibleName(), "Jump to page")
        en_issues = [i for i in audit_widget_accessibility(pager) if i.severity == "warning"]
        self.assertEqual(en_issues, [], f"Unexpected en_US a11y warnings: {en_issues}")

        # Wide view: active page button and inactive page buttons have meaningful accessible names
        host.resize(800, 100)
        _flush()
        page_names = [w.accessibleName() for w in pager._pageWidgets if w.isVisible()]
        self.assertTrue(any("Page 46, current page" in n for n in page_names))
        self.assertTrue(any("Go to page 100" in n for n in page_names))

        host.close()
        host.deleteLater()
        _flush()


class TestM20ContrastAndThemeMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def tearDown(self):
        designTokens.reset()
        qconfig.set(qconfig.themeMode, Theme.LIGHT, save=False)
        clear_surface_cache()
        _flush()

    def test_contrast_ratios_light_dark_normal_hc_matrix(self):
        for theme in (Theme.LIGHT, Theme.DARK):
            for hc in (False, True):
                with self.subTest(theme=theme.name, high_contrast=hc):
                    qconfig.set(qconfig.themeMode, theme, save=False)
                    designTokens.setMaterialMode(
                        MaterialMode.HIGH_CONTRAST if hc else MaterialMode.SOLID
                    )
                    clear_surface_cache()
                    _flush()

                    host = QWidget()
                    spec_content = surface_spec(host, SurfaceRole.CONTENT, SurfaceState.NORMAL)
                    spec_popup = surface_spec(host, SurfaceRole.POPUP, SurfaceState.NORMAL)
                    spec_input = surface_spec(host, SurfaceRole.INPUT, SurfaceState.NORMAL)
                    on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, theme, host)

                    # Pager active button foreground vs accent fill (>= 4.5:1)
                    pager = Pager(20, parent=host)
                    pager.setCurrentPage(5)
                    p_fg = notif_best_fg(spec_input.accent, preferred=on_accent, minRatio=4.5)
                    self.assertGreaterEqual(contrast_ratio(p_fg, spec_input.accent), 4.5)
                    # Accent itself on content/popup >= 3.0:1
                    self.assertGreaterEqual(contrast_ratio(spec_content.accent, spec_content.background), 3.0)
                    # Body text on content & popup >= 4.5:1
                    self.assertGreaterEqual(contrast_ratio(spec_content.foreground, spec_content.background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(spec_content.secondaryForeground, spec_content.background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(spec_popup.foreground, spec_popup.background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(spec_popup.secondaryForeground, spec_popup.background), 4.5)

                    # StepProgressBar completed/error/active contrast
                    step = StepProgressBar(["Init", "Build", "Deploy"], parent=host)
                    step.setCurrentStep(1)
                    step.setStepStatus(2, StepStatus.ERROR)
                    accent = step._accentColor()
                    error = step._errorColor()
                    check_fg = prog_best_fg(accent, preferred=on_accent, minRatio=4.5)
                    err_fg = prog_best_fg(error, minRatio=4.5)
                    self.assertGreaterEqual(contrast_ratio(check_fg, accent), 4.5)
                    self.assertGreaterEqual(contrast_ratio(err_fg, error), 4.5)
                    self.assertGreaterEqual(contrast_ratio(error, spec_content.background), 4.5)

                    # FilledProgressBar fill/paused/error contrast
                    fbar = FilledProgressBar(parent=host, useAni=False)
                    fbar.setValue(60)
                    for st in ("normal", "paused", "error"):
                        fbar.resume()
                        if st == "paused":
                            fbar.pause()
                        elif st == "error":
                            fbar.error()
                        bar_c = fbar.barColor()
                        fg_c = prog_best_fg(bar_c, minRatio=4.5)
                        self.assertGreaterEqual(contrast_ratio(fg_c, bar_c), 4.5)

                    # ProgressPushButton overlay text contrast
                    pbtn = ProgressPushButton("Upload", parent=host, useAni=False)
                    pbtn.setProgressTextVisible(True)
                    pbtn.setValue(100)
                    for st in ("normal", "paused", "error"):
                        pbtn.resume()
                        if st == "paused":
                            pbtn.pause()
                        elif st == "error":
                            pbtn.error()
                        ov = QColor(pbtn.barColor())
                        ov.setAlpha(64 if hc else (72 if theme == Theme.DARK else 56))
                        eff_bg = composite_color(ov, spec_input.background)
                        fg_btn = prog_best_fg(eff_bg, preferred=spec_input.foreground, minRatio=4.5)
                        self.assertGreaterEqual(contrast_ratio(fg_btn, eff_bg), 4.5)

                    host.deleteLater()
                    _flush()

    def test_dark_mode_active_pager_and_step_render_dark_foreground_not_white(self):
        qconfig.set(qconfig.themeMode, Theme.DARK, save=False)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        clear_surface_cache()
        _flush()

        # Verify dark accent (#29f1ff) chooses black foreground (15.12:1), not white (1.39:1)
        accent = semanticColor(SemanticColor.ACCENT, Theme.DARK)
        fg = notif_best_fg(accent, preferred=semanticColor(SemanticColor.TEXT_ON_ACCENT, Theme.DARK), minRatio=4.5)
        self.assertEqual(fg, QColor(0, 0, 0))
        self.assertGreaterEqual(contrast_ratio(fg, accent), 10.0)

        # Verify dark error (#ff99a4) chooses black foreground (10.34:1), not white (2.03:1)
        err = semanticColor(SemanticColor.ERROR, Theme.DARK)
        err_fg = prog_best_fg(err, minRatio=4.5)
        self.assertEqual(err_fg, QColor(0, 0, 0))
        self.assertGreaterEqual(contrast_ratio(err_fg, err), 7.0)

        # Pixel check: dark-mode Pager active button center contains dark glyph pixels on bright accent
        pager = Pager(10)
        pager.setCurrentPage(5)
        pager.resize(pager.sizeHint())
        pager.show()
        _flush()
        active_btn = next(w for w in pager._pageWidgets if hasattr(w, "isActive") and w.isActive())
        img = active_btn.grab().toImage()
        self.assertFalse(img.isNull())
        min_lum = 255
        for x in range(img.width() // 4, img.width() * 3 // 4):
            for y in range(img.height() // 4, img.height() * 3 // 4):
                c = img.pixelColor(x, y)
                lum = int(0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue())
                if lum < min_lum:
                    min_lum = lum
        # Dark text glyphs should produce much lower luminance than cyan fill (~210)
        self.assertLess(min_lum, 100, f"Expected dark glyph pixels on dark active pager button, got min_lum={min_lum}")

        # Pixel check: dark-mode StepProgressBar completed node has dark checkmark on bright cyan
        step = StepProgressBar(["One", "Two", "Three"])
        step.resize(360, 70)
        step.setCurrentStep(1)
        step.setStepStatus(2, StepStatus.ERROR)
        step.show()
        _flush()
        s_img = step.grab().toImage()
        dpr = max(1.0, float(s_img.devicePixelRatio()))
        rad = max(6, int(round(6 * dpr)))
        c0 = step._nodeCenters[0]
        cx0, cy0 = int(round(c0.x() * dpr)), int(round(c0.y() * dpr))
        min_lum_chk = 255
        for dx in range(-rad, rad + 1):
            for dy in range(-rad, rad + 1):
                c = s_img.pixelColor(cx0 + dx, cy0 + dy)
                lum = int(0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue())
                if lum < min_lum_chk:
                    min_lum_chk = lum
        self.assertLess(min_lum_chk, 100, f"Expected dark checkmark on dark completed node, got min_lum={min_lum_chk}")

        c2 = step._nodeCenters[2]
        cx2, cy2 = int(round(c2.x() * dpr)), int(round(c2.y() * dpr))
        min_lum_err = 255
        for dx in range(-rad, rad + 1):
            for dy in range(-rad, rad + 1):
                c = s_img.pixelColor(cx2 + dx, cy2 + dy)
                lum = int(0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue())
                if lum < min_lum_err:
                    min_lum_err = lum
        self.assertLess(min_lum_err, 100, f"Expected dark cross on dark error node, got min_lum={min_lum_err}")

        pager.close()
        pager.deleteLater()
        step.close()
        step.deleteLater()
        _flush()

    def test_hc_progress_bar_sync_and_restore(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        pinfo = ProgressInfoBar(
            InfoBarIcon.INFORMATION, "Uploading", "Archive",
            position=InfoBarPosition.NONE, parent=host,
        )
        ptoast = ProgressToast("Exporting", "CSV", position=InfoBarPosition.NONE, parent=host)
        itoast = IndeterminateProgressToast("Syncing", "Cloud", position=InfoBarPosition.NONE, parent=host, start=False)

        for w in (pinfo, ptoast, itoast):
            w.show()
        _flush()

        self.assertFalse(pinfo.progressBar._lightBarColor.isValid())
        self.assertFalse(ptoast.progressBar._lightBarColor.isValid())
        self.assertFalse(itoast.progressBar._lightBarColor.isValid())

        designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
        _flush()
        hc_accent = semanticColor(SemanticColor.ACCENT, Theme.LIGHT, host)
        self.assertEqual(pinfo.progressBar._lightBarColor, hc_accent)
        self.assertEqual(ptoast.progressBar._lightBarColor, hc_accent)
        self.assertEqual(itoast.progressBar._lightBarColor, hc_accent)

        # Exiting HC restores default invalid QColor()
        designTokens.setMaterialMode(MaterialMode.SOLID)
        _flush()
        self.assertFalse(pinfo.progressBar._lightBarColor.isValid())
        self.assertFalse(ptoast.progressBar._lightBarColor.isValid())
        self.assertFalse(itoast.progressBar._lightBarColor.isValid())

        # Rapid theme/HC switching renders cleanly across P1 controls
        rinfo = RoundProgressInfoBar(
            InfoBarIcon.INFORMATION, "Sync", "Items",
            position=InfoBarPosition.NONE, parent=host,
        )
        rinfo.show()
        pbtn = ProgressPushButton("Run", parent=host, useAni=False)
        pbtn.setProgressTextVisible(True)
        pbtn.setValue(50)
        ipbtn = IndeterminateProgressPushButton("Save", loadingText="Saving", parent=host)
        ipbtn.start()
        step = StepProgressBar(["A", "B", "C"], parent=host)
        ring = MultiSegmentProgressRing(parent=host, useAni=False)
        ring.setSegments([RingSegment(30, QColor("#0078d4"), "Code")])
        gauge = RadialGauge(parent=host, useAni=False)
        gauge.setValue(40)
        for w in (pbtn, ipbtn, step, ring, gauge):
            w.show()

        for theme, mat in (
            (Theme.LIGHT, MaterialMode.SOLID),
            (Theme.DARK, MaterialMode.SOLID),
            (Theme.LIGHT, MaterialMode.HIGH_CONTRAST),
            (Theme.DARK, MaterialMode.HIGH_CONTRAST),
        ):
            qconfig.set(qconfig.themeMode, theme, save=False)
            designTokens.setMaterialMode(mat)
            clear_surface_cache()
            _flush()
            for w in (pinfo, rinfo, ptoast, itoast, pbtn, ipbtn, step, ring, gauge):
                self.assertFalse(w.grab().isNull())

        for w in (pinfo, rinfo, ptoast, itoast, pbtn, ipbtn, step, ring, gauge):
            w.close()
            w.deleteLater()
        host.close()
        host.deleteLater()
        _flush()


class TestM20DensityFocusKeyboardAndA11y(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def tearDown(self):
        designTokens.reset()
        qconfig.set(qconfig.themeMode, Theme.LIGHT, save=False)
        clear_surface_cache()
        _flush()

    def test_density_scaling_for_p1_controls(self):
        host = QWidget()
        host.resize(640, 480)
        toast = Toast("Notice", "Body", position=InfoBarPosition.NONE, parent=host, duration=-1)
        ptoast = ProgressToast("Export", "Body", position=InfoBarPosition.NONE, parent=host)
        pinfo = ProgressInfoBar(InfoBarIcon.INFORMATION, "Upload", "Body", position=InfoBarPosition.NONE, parent=host)
        pbtn = ProgressPushButton("Upload", parent=host, useAni=False)
        ipbtn = IndeterminateProgressPushButton("Save", parent=host)
        step = StepProgressBar([("Draft", "Desc"), ("Publish", "Desc")], parent=host)
        pager = Pager(10, parent=host)

        heights = {}
        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(mode)
            _flush()
            heights[mode] = {
                "pbtn": pbtn.minimumHeight(),
                "ipbtn": ipbtn.minimumHeight(),
                "step": step.sizeHint().height(),
                "step_r": step._nodeRadius,
                "toast_btn": toast.closeButton.height(),
                "ptoast_btn": ptoast.closeButton.height(),
                "pinfo_bar_w": pinfo.progressBar.minimumWidth(),
                "pager_btn": pager.prevButton.height(),
            }

        for key in ("pbtn", "ipbtn", "step", "step_r", "toast_btn", "ptoast_btn", "pinfo_bar_w", "pager_btn"):
            self.assertLess(
                heights[DensityMode.COMPACT][key],
                heights[DensityMode.STANDARD][key],
                f"{key}: compact should be smaller than standard ({heights})",
            )
            self.assertLess(
                heights[DensityMode.STANDARD][key],
                heights[DensityMode.COMFORTABLE][key],
                f"{key}: standard should be smaller than comfortable ({heights})",
            )

        host.close()
        host.deleteLater()
        _flush()

    def test_p1_keyboard_focus_and_accessibility_descriptions(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        # Toast Escape dismiss & accessible names
        toast = Toast("Alert", "Details", isClosable=True, duration=-1, position=InfoBarPosition.NONE, parent=host)
        toast.setLocale(QLocale("en_US"))
        QApplication.sendEvent(toast, QEvent(QEvent.LocaleChange))
        closed = []
        toast.closed.connect(lambda: closed.append(True))
        toast.show()
        self.assertEqual(toast.accessibleName(), "Alert")
        self.assertNotEqual(toast.closeButton.focusPolicy(), Qt.NoFocus)
        QTest.keyClick(toast, Qt.Key_Escape)
        self.assertEqual(closed, [True])

        # SimpleToastView Escape dismiss
        simple = SimpleToastView("Saved", isClosable=True, parent=host)
        s_closed = []
        simple.closed.connect(lambda: s_closed.append(True))
        simple.show()
        QTest.keyClick(simple, Qt.Key_Escape)
        self.assertEqual(s_closed, [True])

        # ProgressInfoBar Escape close & live a11y description
        pinfo = ProgressInfoBar(
            InfoBarIcon.INFORMATION, "Uploading", "file.bin",
            isClosable=True, duration=-1, position=InfoBarPosition.NONE, parent=host,
        )
        pinfo.setLocale(QLocale("en_US"))
        QApplication.sendEvent(pinfo, QEvent(QEvent.LocaleChange))
        pinfo.show()
        pinfo.setValue(42)
        self.assertIn("42%", pinfo.progressBar.accessibleDescription())
        pinfo.error()
        self.assertIn("Error", pinfo.progressBar.accessibleDescription())
        pinfo.close()

        # ProgressPushButton & IndeterminateProgressPushButton a11y + focus
        pbtn = ProgressPushButton("Upload", parent=host, useAni=False)
        pbtn.setLocale(QLocale("en_US"))
        pbtn.setValue(65)
        self.assertIn("65%", pbtn.accessibleDescription())
        pbtn.pause()
        self.assertIn("Paused", pbtn.accessibleDescription())
        self.assertNotEqual(pbtn.focusPolicy(), Qt.NoFocus)

        ipbtn = IndeterminateProgressPushButton("Save", parent=host)
        ipbtn.setLocale(QLocale("en_US"))
        ipbtn.start()
        self.assertIn("Loading", ipbtn.accessibleDescription())
        ipbtn.stop()
        self.assertEqual(ipbtn.accessibleDescription(), "")

        # StepProgressBar keyboard + Space emits stepClicked when clickable
        step = StepProgressBar(["Draft", "Review", "Ship"], parent=host)
        step.setLocale(QLocale("en_US"))
        step.setClickable(True)
        step.resize(360, 64)
        step.show()
        step_clicked = []
        step.stepClicked.connect(step_clicked.append)
        QTest.keyClick(step, Qt.Key_Right)
        self.assertEqual(step.currentStep(), 1)
        self.assertIn("Step 2 of 3", step.accessibleDescription())
        QTest.keyClick(step, Qt.Key_Space)
        self.assertEqual(step_clicked, [1])
        QTest.keyClick(step, Qt.Key_End)
        self.assertEqual(step.currentStep(), 2)
        QTest.keyClick(step, Qt.Key_Home)
        self.assertEqual(step.currentStep(), 0)

        for w in (toast, simple, pinfo, pbtn, ipbtn, step):
            w.deleteLater()
        host.close()
        host.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
