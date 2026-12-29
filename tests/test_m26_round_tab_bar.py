# coding:utf-8
"""M26.1 deterministic regressions for RoundTabBar narrow-width legibility, overflow & HC polish."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    clear_surface_cache,
    control_state_spec,
    set_surface_material_override,
)
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.common.theme_a11y import composite_color, contrast_ratio
from qfluentwidgets.components.widgets.views_tabs import RoundTabBar, RoundTabWidget


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


class TestM26RoundTabBar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._orig_locale = QLocale()
        self._orig_density = designTokens.density()
        self._orig_material = designTokens.materialMode()
        setTheme(Theme.LIGHT)
        designTokens.setDensity(DensityMode.STANDARD)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        clear_surface_cache()
        _flush()

    def tearDown(self):
        QLocale.setDefault(self._orig_locale)
        designTokens.setDensity(self._orig_density)
        designTokens.setMaterialMode(self._orig_material)
        setTheme(Theme.LIGHT)
        clear_surface_cache()
        _flush()

    def _make_bar(self, titles, width: int = 320) -> RoundTabBar:
        bar = RoundTabBar()
        bar.resize(width, bar.height())
        for i, title in enumerate(titles):
            bar.addTab(f"k{i}", title)
        bar.show()
        _flush()
        return bar

    def _assert_active_visible_in_viewport(self, bar: RoundTabBar, index: int) -> None:
        item = bar.tabItem(index)
        scroll_x = bar.horizontalScrollBar().value()
        vp_w = bar.viewport().width()
        geom = item.geometry()
        self.assertGreaterEqual(
            geom.left(),
            scroll_x,
            f"Active tab {index} clipped on left: geom={geom}, scroll_x={scroll_x}, vp_w={vp_w}",
        )
        self.assertLessEqual(
            geom.right() + 1,
            scroll_x + vp_w + 1,
            f"Active tab {index} clipped on right: geom={geom}, scroll_x={scroll_x}, vp_w={vp_w}",
        )

    def test_01_narrow_320_active_title_priority_short_en(self):
        titles = ["Overview", "Layout", "Verify"]
        bar = self._make_bar(titles, width=320)
        try:
            for active_idx, expected_title in enumerate(titles):
                bar.setCurrentIndex(active_idx)
                _flush()
                active_item = bar.tabItem(active_idx)
                self.assertEqual(active_item.displayedText(), expected_title)
                self.assertEqual(active_item.width(), active_item.preferredTabWidth())
                for other_idx in range(len(titles)):
                    if other_idx != active_idx:
                        self.assertGreater(
                            active_item.width(),
                            bar.tabItem(other_idx).width(),
                            f"Active tab {active_idx} should be wider than inactive {other_idx}",
                        )
                self._assert_active_visible_in_viewport(bar, active_idx)
                self.assertFalse(bar.grab().isNull())

            # Wide container hides overflow button and fits all full titles
            bar.resize(640, bar.height())
            _flush()
            self.assertFalse(bar.overflowButton.isVisible())
            for i, title in enumerate(titles):
                self.assertEqual(bar.tabItem(i).displayedText(), title)
        finally:
            bar.close()
            bar.deleteLater()
            _flush()

    def test_02_long_chinese_and_english_prefix_overflow_menu_and_discoverability(self):
        cases = [
            (
                "zh_long",
                ["系统监控与实时诊断面板", "高分辨率三维点云可视化", "批量数据导入与冲突恢复"],
                True,
            ),
            (
                "en_prefix",
                ["Configuration Overview", "Configuration Validation", "Configuration Export"],
                False,
            ),
        ]
        for label, titles, expect_full_active in cases:
            bar = self._make_bar(titles, width=320)
            try:
                self.assertTrue(bar.overflowButton.isVisible(), f"{label}: overflowButton should be visible")

                # Overflow button sits inside the bar bounds on the right
                self.assertLessEqual(bar.overflowButton.geometry().right() + 1, bar.width())
                self.assertGreaterEqual(bar.overflowButton.geometry().left(), bar.viewport().width() - 2)

                # Full title discoverability via toolTip & accessibleName on every item
                for i, full_title in enumerate(titles):
                    item = bar.tabItem(i)
                    self.assertEqual(item.accessibleName(), full_title, f"{label}[{i}] accessibleName")
                    self.assertEqual(item.toolTip(), full_title, f"{label}[{i}] toolTip")
                    self.assertIn(full_title, item.closeButton.accessibleName(), f"{label}[{i}] close a11y")

                # Active tab gets priority width and stays scrolled into view
                active_item = bar.tabItem(0)
                pref_w = active_item.preferredTabWidth()
                if expect_full_active or pref_w < bar.tabMaximumWidth():
                    self.assertEqual(active_item.width(), min(pref_w, bar.tabMaximumWidth()), label)
                    self.assertEqual(active_item.displayedText(), titles[0], label)
                else:
                    self.assertEqual(active_item.width(), bar.tabMaximumWidth(), label)
                    self.assertTrue(
                        active_item.displayedText() == titles[0] or active_item.displayedText().endswith("…"),
                        label,
                    )
                self.assertGreater(active_item.width(), bar.tabItem(1).width(), label)
                self._assert_active_visible_in_viewport(bar, 0)

                # Inactive narrow tabs clearly show ellipsis when truncated
                self.assertTrue(bar.tabItem(1).displayedText().endswith("…"), label)

                # Open overflow menu and verify every full untruncated title + active indicator
                bar.overflowButton.click()
                _flush()
                menu = bar._overflowMenu
                self.assertIsNotNone(menu, f"{label}: overflow menu should be created")
                self.assertTrue(menu.isVisible(), f"{label}: overflow menu should be visible")
                actions = menu.actions()
                self.assertEqual([a.text() for a in actions], titles, label)
                self.assertTrue(actions[0].isChecked(), f"{label}: active action checked")
                self.assertFalse(actions[1].isChecked(), f"{label}: inactive action unchecked")

                # Selecting item 2 from overflow menu switches active tab & scrolls it into view
                actions[2].trigger()
                menu.close()
                _flush()
                self.assertEqual(bar.currentIndex(), 2, label)
                self._assert_active_visible_in_viewport(bar, 2)
                item2 = bar.tabItem(2)
                pref2_w = item2.preferredTabWidth()
                if expect_full_active or pref2_w < bar.tabMaximumWidth():
                    self.assertEqual(item2.width(), min(pref2_w, bar.tabMaximumWidth()), label)
                    self.assertEqual(item2.displayedText(), titles[2], label)
                else:
                    self.assertEqual(item2.width(), bar.tabMaximumWidth(), label)
                self.assertGreater(item2.width(), bar.tabItem(0).width(), label)
            finally:
                if bar._overflowMenu is not None:
                    bar._overflowMenu.close()
                bar.close()
                bar.deleteLater()
                _flush()

    def test_03_font_scaling_125_percent_no_vertical_clipping(self):
        bar = self._make_bar(["Overview", "Layout", "Verify"], width=360)
        try:
            base_font = QFont(bar.font())
            base_bar_h = bar.height()
            base_item_h = bar.tabItem(0).height()

            scaled_font = QFont(base_font)
            base_pt = base_font.pointSizeF() if base_font.pointSizeF() > 0 else 10.0
            scaled_font.setPointSizeF(base_pt * 1.25)
            bar.setFont(scaled_font)
            _flush()

            # Check font metrics fit strictly inside every tab item height with vertical breathing room
            for i in range(bar.count()):
                item = bar.tabItem(i)
                fm_h = item.fontMetrics().height()
                self.assertGreaterEqual(
                    item.height(),
                    fm_h + 12,
                    f"Tab {i} height {item.height()} too tight for scaled font height {fm_h}",
                )
                self.assertGreaterEqual(bar.height(), item.height() + 6)
                self.assertLessEqual(
                    item.closeButton.geometry().bottom(),
                    item.height(),
                )
                self.assertGreaterEqual(item.closeButton.geometry().top(), 0)

            # Even larger 2.0x font must grow bar & item heights dynamically
            huge_font = QFont(base_font)
            huge_font.setPointSizeF(base_pt * 2.0)
            bar.setFont(huge_font)
            _flush()
            self.assertGreater(bar.tabItem(0).height(), base_item_h)
            self.assertGreater(bar.height(), base_bar_h)
            self.assertGreaterEqual(bar.tabItem(0).height(), bar.tabItem(0).fontMetrics().height() + 12)
            self.assertFalse(bar.grab().isNull())
        finally:
            bar.close()
            bar.deleteLater()
            _flush()

    def test_04_wcag_contrast_and_high_contrast_visual_polish(self):
        probe = QWidget()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(MaterialMode.SOLID)
                    set_surface_material_override(probe, mat)
                    base = semanticColor(SemanticColor.BG_BASE, theme=theme, widget=probe)

                    sel = control_state_spec(probe, SurfaceRole.CARD, selected=True, theme=theme)
                    sel_bg = composite_color(sel.background, base) if sel.background.alpha() < 255 else sel.background
                    sel_ratio = contrast_ratio(sel.foreground, sel_bg)
                    acc_ratio = contrast_ratio(sel.accent, sel_bg)
                    self.assertGreaterEqual(sel_ratio, 4.5, f"Active {theme}/{mat}: {sel_ratio:.2f}")
                    self.assertGreaterEqual(acc_ratio, 3.0, f"Accent {theme}/{mat}: {acc_ratio:.2f}")

                    for state_name, kw in (("normal", {}), ("hover", {"hovered": True}), ("pressed", {"pressed": True})):
                        nav = control_state_spec(probe, SurfaceRole.NAV, theme=theme, **kw)
                        nav_bg = composite_color(nav.background, base) if nav.background.alpha() < 255 else nav.background
                        ratio = contrast_ratio(nav.secondaryForeground, nav_bg)
                        self.assertGreaterEqual(ratio, 4.5, f"Inactive {theme}/{mat}/{state_name}: {ratio:.2f}")
        finally:
            probe.deleteLater()
            _flush()

        # Verify High Contrast idle inactive tab & close button omit heavy outer border clutter
        setTheme(Theme.LIGHT)
        designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
        clear_surface_cache()
        tw = RoundTabWidget(autoClose=True)
        tw.addTab(QLabel("A"), "Overview", routeKey="a")
        tw.addTab(QLabel("B"), "Layout", routeKey="b")
        tw.addTab(QLabel("C"), "Verify", routeKey="c")
        tw.resize(520, 120)
        tw.show()
        _flush()
        try:
            bar = tw.tabBar
            active_item = bar.tabItem(0)
            idle_item = bar.tabItem(1)
            idle_close = idle_item.closeButton
            self.assertTrue(idle_close._hcBorderOnlyOnInteract)
            self.assertFalse(bar.overflowButton._hcBorderOnlyOnInteract)

            bar_img = bar.grab().toImage()
            idle_img = idle_item.grab().toImage()
            active_img = active_item.grab().toImage()
            self.assertFalse(bar_img.isNull())
            self.assertFalse(idle_img.isNull())
            self.assertFalse(active_img.isNull())
            self.assertNotEqual(idle_img, active_img)

            # Active tab draws border along its top pill edge; idle inactive tab stays clean without it
            hc_spec = control_state_spec(bar, SurfaceRole.CARD, selected=True, theme=Theme.LIGHT)
            border_rgb = (hc_spec.border.red(), hc_spec.border.green(), hc_spec.border.blue())
            dpr = max(1.0, float(active_img.devicePixelRatio()))
            scan_y_max = max(3, int(round(4.0 * dpr)))
            act_cx = active_img.width() // 2
            idle_cx = idle_img.width() // 2
            active_top_rgbs = [
                (
                    active_img.pixelColor(act_cx, y).red(),
                    active_img.pixelColor(act_cx, y).green(),
                    active_img.pixelColor(act_cx, y).blue(),
                )
                for y in range(min(scan_y_max, active_img.height()))
            ]
            idle_top_rgbs = [
                (
                    idle_img.pixelColor(idle_cx, y).red(),
                    idle_img.pixelColor(idle_cx, y).green(),
                    idle_img.pixelColor(idle_cx, y).blue(),
                )
                for y in range(min(scan_y_max, idle_img.height()))
            ]
            self.assertIn(
                border_rgb,
                active_top_rgbs,
                f"Active tab should draw crisp High Contrast border (sampled={active_top_rgbs})",
            )
            self.assertNotIn(
                border_rgb,
                idle_top_rgbs,
                f"Idle inactive tab should not draw heavy High Contrast border (sampled={idle_top_rgbs})",
            )

            # Idle close button omits border; focused close button renders crisp border/ring
            close_img_idle = idle_close.grab().toImage()
            idle_close.setFocus(Qt.FocusReason.TabFocusReason)
            _flush()
            close_img_focus = idle_close.grab().toImage()
            self.assertNotEqual(close_img_idle, close_img_focus)
        finally:
            tw.close()
            tw.deleteLater()
            _flush()

    def test_05_keyboard_navigation_and_overflow_bilingual_a11y(self):
        titles = ["Alpha", "Beta", "Gamma", "Delta"]
        bar = self._make_bar(titles, width=320)
        try:
            self.assertTrue(bar.overflowButton.isVisible())

            # Bilingual accessible names & tooltips on overflowButton
            QLocale.setDefault(QLocale("zh_CN"))
            QApplication.sendEvent(bar, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(bar.overflowButton.accessibleName(), "更多标签页")
            self.assertEqual(bar.overflowButton.toolTip(), "更多标签页")

            QLocale.setDefault(QLocale("en_US"))
            QApplication.sendEvent(bar, QEvent(QEvent.Type.LanguageChange))
            _flush()
            self.assertEqual(bar.overflowButton.accessibleName(), "More tabs")
            self.assertEqual(bar.overflowButton.toolTip(), "More tabs")

            # Explicit caller override preserved across locale switches
            bar.overflowButton.setAccessibleName("Custom Overflow")
            QLocale.setDefault(QLocale("zh_CN"))
            QApplication.sendEvent(bar, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(bar.overflowButton.accessibleName(), "Custom Overflow")

            # Enter/Space activates overflow button
            bar.overflowButton.setFocus(Qt.FocusReason.TabFocusReason)
            QTest.keyClick(bar.overflowButton, Qt.Key.Key_Return)
            _flush()
            self.assertIsNotNone(bar._overflowMenu)
            self.assertTrue(bar._overflowMenu.isVisible())
            bar._overflowMenu.close()
            _flush()

            # Keyboard navigation: Right, Left, Home, End, Enter, Space, Ctrl+W
            closed = []
            bar.tabCloseRequested.connect(closed.append)
            bar.tabItem(0).setFocus(Qt.FocusReason.TabFocusReason)

            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_Right)
            _flush()
            self.assertEqual(bar.currentIndex(), 1)
            self._assert_active_visible_in_viewport(bar, 1)

            QTest.keyClick(bar.tabItem(1), Qt.Key.Key_End)
            _flush()
            self.assertEqual(bar.currentIndex(), 3)
            self._assert_active_visible_in_viewport(bar, 3)

            QTest.keyClick(bar.tabItem(3), Qt.Key.Key_Left)
            _flush()
            self.assertEqual(bar.currentIndex(), 2)

            QTest.keyClick(bar.tabItem(2), Qt.Key.Key_Home)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)

            bar.setFocus(Qt.FocusReason.TabFocusReason)
            QTest.keyClick(bar, Qt.Key.Key_Space)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)

            QTest.keyClick(bar, Qt.Key.Key_Return)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)

            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)
            _flush()
            self.assertEqual(closed, [0])

            # Ensure Tab focus policy stays enabled on bar, items, close buttons, and overflow button
            self.assertNotEqual(bar.focusPolicy(), Qt.FocusPolicy.NoFocus)
            self.assertNotEqual(bar.overflowButton.focusPolicy(), Qt.FocusPolicy.NoFocus)
            self.assertNotEqual(bar.tabItem(0).focusPolicy(), Qt.FocusPolicy.NoFocus)
            self.assertNotEqual(bar.tabItem(0).closeButton.focusPolicy(), Qt.FocusPolicy.NoFocus)
        finally:
            if bar._overflowMenu is not None:
                bar._overflowMenu.close()
            bar.close()
            bar.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
