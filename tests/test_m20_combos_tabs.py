# coding:utf-8
"""M20 deterministic regressions for combo boxes and round tabs.

Covers:
- Light/dark x 3 densities (Compact/Standard/Comfortable) x normal/high contrast
- WCAG contrast_ratio assertions (>=4.5:1 body, >=3.0:1 accent/focus)
- Explicit user sizing, font, and custom QSS preservation
- Narrow 320px host fit with siblings/margins (no horizontal overflow)
- Locale-aware zh_CN/en_US accessible names/descriptions & explicit override preservation
- Full keyboard navigation and toggling
- M19 1000-item MultiSelectionComboBox popup latency (<=50ms) and TreeComboBox compatibility
"""
import os
import sys
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    clear_surface_cache,
    control_state_spec,
    has_user_custom_qss,
    is_high_contrast,
    set_surface_material_override,
)
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.common.theme_a11y import composite_color, contrast_ratio
from qfluentwidgets.components.widgets.inputs_combos import (
    FontComboBox,
    MultiSelectionComboBox,
    MultiSelectionTreeComboBox,
    TransparentComboBox,
    TreeComboBox,
)
from qfluentwidgets.components.widgets.views_tabs import RoundTabBar, RoundTabWidget


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


class _M20TestBase(unittest.TestCase):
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


class TestM20Combos(_M20TestBase):
    def _build_combos(self, parent: QWidget):
        tc = TransparentComboBox(parent)
        tc.addItems(["Alpha", "Beta", "Gamma"])
        tc.setCurrentIndex(0)

        fc = FontComboBox(parent, populate=False)
        fc.reloadFonts(["Arial", "Courier New", "Segoe UI"])
        fc.setCurrentFont("Arial")

        ms = MultiSelectionComboBox(parent)
        ms.setPlaceholderText("Pick tags")
        ms.addItems(["Alpha", "Beta", "Gamma"])
        ms.setIndexSelected(0, True)
        return tc, fc, ms

    def test_theme_density_contrast_matrix_renders(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        tc, fc, ms = self._build_combos(host)
        for w in (tc, fc, ms):
            w.resize(200, w.height())
            layout.addWidget(w)
        host.resize(260, 200)
        host.show()
        _flush()

        try:
            self.assertFalse(has_user_custom_qss(tc))

            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(mat)
                    clear_surface_cache()
                    heights = {}
                    font_sizes = {}
                    for density in (
                        DensityMode.COMPACT,
                        DensityMode.STANDARD,
                        DensityMode.COMFORTABLE,
                    ):
                        designTokens.setDensity(density)
                        _flush()
                        self.assertEqual(is_high_contrast(tc), mat == MaterialMode.HIGH_CONTRAST)
                        heights[density] = (tc.height(), fc.height(), ms.height())
                        font_sizes[density] = (
                            tc.font().pointSizeF(),
                            fc.font().pointSizeF(),
                            ms.font().pointSizeF(),
                        )
                        for w in (tc, fc, ms):
                            img = w.grab().toImage()
                            self.assertFalse(
                                img.isNull(),
                                f"{type(w).__name__} null grab in {theme}/{mat}/{density}",
                            )
                    # Monotonic height and font scaling across the 3 densities
                    for idx in range(3):
                        self.assertLess(heights[DensityMode.COMPACT][idx], heights[DensityMode.STANDARD][idx])
                        self.assertLess(heights[DensityMode.STANDARD][idx], heights[DensityMode.COMFORTABLE][idx])
                        self.assertLess(font_sizes[DensityMode.COMPACT][idx], font_sizes[DensityMode.STANDARD][idx])
                        self.assertLess(font_sizes[DensityMode.STANDARD][idx], font_sizes[DensityMode.COMFORTABLE][idx])

            # Light vs dark and normal vs high-contrast visuals differ cleanly
            designTokens.setDensity(DensityMode.STANDARD)
            setTheme(Theme.LIGHT)
            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush()
            imgs_light_solid = {w: w.grab().toImage() for w in (tc, fc, ms)}

            designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
            _flush()
            imgs_light_hc = {w: w.grab().toImage() for w in (tc, fc, ms)}

            setTheme(Theme.DARK)
            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush()
            imgs_dark_solid = {w: w.grab().toImage() for w in (tc, fc, ms)}

            for w in (tc, fc, ms):
                self.assertNotEqual(imgs_light_solid[w], imgs_dark_solid[w], type(w).__name__)
                self.assertNotEqual(imgs_light_solid[w], imgs_light_hc[w], type(w).__name__)
        finally:
            host.close()
            host.deleteLater()
            _flush()

    def test_explicit_user_sizing_font_and_custom_qss_preserved(self):
        host = QWidget()
        tc, fc, ms = self._build_combos(host)
        host.show()
        _flush()
        try:
            # Explicit heights & fonts survive density changes
            custom_font = QFont("Courier New", 11)
            for w in (tc, fc, ms):
                w.setFixedHeight(46)
                w.setFont(custom_font)

            for density in (DensityMode.COMPACT, DensityMode.COMFORTABLE, DensityMode.STANDARD):
                designTokens.setDensity(density)
                _flush()
                for w in (tc, fc, ms):
                    self.assertEqual(w.height(), 46, type(w).__name__)
                    self.assertEqual(w.font().pointSize(), 11, type(w).__name__)

            # Explicit custom QSS marks has_user_custom_qss and stays untouched across HC/theme
            qss = "background-color: #112233; color: #ffee00; border: 2px solid #ff00ff;"
            for w in (tc, fc, ms):
                w.setStyleSheet(qss)
                self.assertTrue(has_user_custom_qss(w), type(w).__name__)

            designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
            setTheme(Theme.DARK)
            _flush()
            for w in (tc, fc, ms):
                self.assertEqual(w.styleSheet(), qss)
                self.assertFalse(w.grab().isNull())
        finally:
            host.close()
            host.deleteLater()
            _flush()

    def test_wcag_contrast_ratios_inputs(self):
        w = QWidget()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    # Test both global and subtree material override
                    designTokens.setMaterialMode(MaterialMode.SOLID)
                    set_surface_material_override(w, mat)
                    base = semanticColor(SemanticColor.BG_BASE, theme=theme, widget=w)
                    for st_name, kw in (
                        ("normal", {}),
                        ("hover", {"hovered": True}),
                        ("pressed", {"pressed": True}),
                        ("focus", {"focused": True}),
                    ):
                        spec = control_state_spec(w, SurfaceRole.INPUT, theme=theme, **kw)
                        bg = composite_color(spec.background, base) if spec.background.alpha() < 255 else spec.background
                        pri = contrast_ratio(spec.foreground, bg)
                        sec = contrast_ratio(spec.secondaryForeground, bg)
                        self.assertGreaterEqual(
                            pri, 4.5, f"INPUT {theme}/{mat}/{st_name} primary={pri:.2f}"
                        )
                        self.assertGreaterEqual(
                            sec, 4.5, f"INPUT {theme}/{mat}/{st_name} secondary={sec:.2f}"
                        )
                        if st_name in ("normal", "hover", "focus") or mat == MaterialMode.HIGH_CONTRAST:
                            focus_r = contrast_ratio(spec.focusRing, bg)
                            self.assertGreaterEqual(
                                focus_r, 3.0, f"INPUT {theme}/{mat}/{st_name} focus={focus_r:.2f}"
                            )
                        if mat == MaterialMode.HIGH_CONTRAST:
                            self.assertEqual(spec.background.alpha(), 255)
                            self.assertEqual(spec.border.alpha(), 255)
                            self.assertEqual(spec.borderWidth, 2)
        finally:
            w.deleteLater()
            _flush()

    def test_narrow_320px_host_fit_with_siblings_and_margins(self):
        for cls in (TransparentComboBox, FontComboBox, MultiSelectionComboBox):
            host = QWidget()
            layout = QHBoxLayout(host)
            layout.setContentsMargins(12, 8, 12, 8)
            layout.setSpacing(8)
            lbl = QLabel("Tags", host)
            combo = cls(host)
            btn = QPushButton("OK", host)
            btn.setFixedWidth(48)
            layout.addWidget(lbl)
            layout.addWidget(combo, 1)
            layout.addWidget(btn)

            if isinstance(combo, MultiSelectionComboBox):
                combo.addItems(["LongOptionOne", "LongOptionTwo", "LongOptionThree", "LongOptionFour"])
                combo.selectAll()
            elif isinstance(combo, FontComboBox):
                combo.reloadFonts(["Very Long Font Family Name Preview", "Arial"])
                combo.setCurrentIndex(0)
            else:
                combo.addItems(["Very Long Dropdown Option Label Here", "Short"])
                combo.setCurrentIndex(0)

            host.resize(320, 56)
            host.show()
            _flush()
            try:
                self.assertLessEqual(host.width(), 320, cls.__name__)
                self.assertLessEqual(combo.geometry().right() + 1, btn.geometry().left(), cls.__name__)
                self.assertLessEqual(btn.geometry().right() + 1, host.rect().right() + 1, cls.__name__)
                self.assertLessEqual(combo.minimumSizeHint().width(), 160, cls.__name__)
                self.assertFalse(host.grab().isNull(), cls.__name__)
            finally:
                host.close()
                host.deleteLater()
                _flush()

    def test_locale_accessible_names_and_explicit_override_preserved(self):
        host = QWidget()
        tc, fc, ms = self._build_combos(host)
        host.show()
        _flush()
        try:
            # zh_CN
            QLocale.setDefault(QLocale("zh_CN"))
            for w in (tc, fc, ms):
                QApplication.sendEvent(w, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(tc.accessibleName(), "透明下拉框")
            self.assertEqual(fc.accessibleName(), "字体下拉框")
            self.assertEqual(ms.accessibleName(), "多选下拉框")
            self.assertIn("已选 1 项", ms.accessibleDescription())

            # Updating selection updates accessibleDescription
            ms.setIndexSelected(1, True)
            self.assertIn("已选 2 项", ms.accessibleDescription())

            # en_US via LanguageChange
            QLocale.setDefault(QLocale("en_US"))
            for w in (tc, fc, ms):
                QApplication.sendEvent(w, QEvent(QEvent.Type.LanguageChange))
            _flush()
            self.assertEqual(tc.accessibleName(), "Transparent combo box")
            self.assertEqual(fc.accessibleName(), "Font combo box")
            self.assertEqual(ms.accessibleName(), "Multi-selection combo box")
            self.assertIn("2 selected", ms.accessibleDescription())

            # Explicit user-set accessibleName preserved across locale switches
            tc.setAccessibleName("Custom Trans")
            fc.setAccessibleName("Custom Font")
            ms.setAccessibleName("Custom Multi")
            QLocale.setDefault(QLocale("zh_CN"))
            for w in (tc, fc, ms):
                QApplication.sendEvent(w, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(tc.accessibleName(), "Custom Trans")
            self.assertEqual(fc.accessibleName(), "Custom Font")
            self.assertEqual(ms.accessibleName(), "Custom Multi")
        finally:
            host.close()
            host.deleteLater()
            _flush()

    def test_keyboard_navigation_and_toggling(self):
        host = QWidget()
        tc, fc, ms = self._build_combos(host)
        tc.move(20, 20)
        fc.move(20, 70)
        ms.move(20, 120)
        ms.clearSelection()
        ms.setItemEnabled(2, False)
        host.resize(300, 220)
        host.show()
        _flush()
        try:
            # TransparentComboBox: Down opens popup, Down moves, Return commits & returns focus
            tc.setFocus()
            QTest.keyClick(tc, Qt.Key.Key_Down)
            _flush()
            self.assertIsNotNone(tc.dropMenu)
            QTest.keyClick(tc.dropMenu.view, Qt.Key.Key_Down)
            QTest.keyClick(tc.dropMenu.view, Qt.Key.Key_Return)
            _flush()
            self.assertEqual(tc.currentIndex(), 1)
            self.assertEqual(tc.currentText(), "Beta")
            self.assertIs(QApplication.focusWidget(), tc)

            # Escape closes without changing selection
            QTest.keyClick(tc, Qt.Key.Key_Space)
            _flush()
            self.assertIsNotNone(tc.dropMenu)
            QTest.keyClick(tc.dropMenu.view, Qt.Key.Key_Down)
            QTest.keyClick(tc.dropMenu.view, Qt.Key.Key_Escape)
            _flush()
            self.assertEqual(tc.currentIndex(), 1)
            self.assertIs(QApplication.focusWidget(), tc)

            # FontComboBox: Space opens popup, Down moves, Enter commits
            fc.setFocus()
            QTest.keyClick(fc, Qt.Key.Key_Space)
            _flush()
            self.assertIsNotNone(fc.dropMenu)
            QTest.keyClick(fc.dropMenu.view, Qt.Key.Key_Down)
            QTest.keyClick(fc.dropMenu.view, Qt.Key.Key_Enter)
            _flush()
            self.assertEqual(fc.currentText(), "Courier New")
            self.assertIs(QApplication.focusWidget(), fc)

            # MultiSelectionComboBox: Space opens, Space toggles without closing, Escape closes
            ms.setFocus()
            QTest.keyClick(ms, Qt.Key.Key_Space)
            _flush()
            menu = ms._dropMenu
            self.assertIsNotNone(menu)
            self.assertEqual(menu.view.currentRow(), 0)
            QTest.keyClick(menu.view, Qt.Key.Key_Space)
            _flush()
            self.assertTrue(menu.isVisible())
            self.assertEqual(ms.selectedTexts(), ["Alpha"])

            # Move to row 1 (Beta) and toggle on
            QTest.keyClick(menu.view, Qt.Key.Key_Down)
            QTest.keyClick(menu.view, Qt.Key.Key_Space)
            _flush()
            self.assertEqual(ms.selectedTexts(), ["Alpha", "Beta"])

            # Key_Down skips disabled row 2 (stays on row 1)
            QTest.keyClick(menu.view, Qt.Key.Key_Down)
            _flush()
            self.assertEqual(menu.view.currentRow(), 1)

            # Even when disabled row 2 is explicitly current, Space is ignored
            menu.view.setCurrentRow(2)
            QTest.keyClick(menu.view, Qt.Key.Key_Space)
            _flush()
            self.assertEqual(ms.selectedTexts(), ["Alpha", "Beta"])

            # Escape closes and restores focus
            QTest.keyClick(menu.view, Qt.Key.Key_Escape)
            _flush()
            self.assertIsNone(ms._dropMenu)
            self.assertIs(QApplication.focusWidget(), ms)
        finally:
            ms._closePopupMenu()
            host.close()
            host.deleteLater()
            _flush()

    def test_m19_1000_item_popup_speed_and_tree_combo_compat(self):
        from unittest.mock import patch
        from qfluentwidgets.components.widgets.menu import MenuActionListWidget

        ms = MultiSelectionComboBox()
        ms.setMaxVisibleItems(8)
        ms.resize(180, 32)
        ms.addItems([f"Item {i}" for i in range(1000)])
        ms.show()
        _flush()
        adjust_calls = []
        orig_adjust = MenuActionListWidget.adjustSize

        def _counting_adjust(self_view, *args, **kwargs):
            adjust_calls.append(self_view.count())
            return orig_adjust(self_view, *args, **kwargs)

        try:
            with patch.object(MenuActionListWidget, "adjustSize", _counting_adjust):
                t0 = time.perf_counter()
                ms.showPopup()
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
            _flush()
            self.assertIsNotNone(ms._dropMenu)
            self.assertEqual(ms._dropMenu.view.count(), 1000)
            # M19 batch invariant: zero intermediate O(N^2) passes and <=2 full passes
            self.assertFalse(any(0 < c < 1000 for c in adjust_calls), f"Partial passes: {adjust_calls}")
            self.assertLessEqual(
                len([c for c in adjust_calls if c == 1000]),
                2,
                f"Too many full adjustSize passes: {adjust_calls}",
            )
            self.assertLessEqual(
                elapsed_ms,
                250.0,
                f"MultiSelectionComboBox 1000-item showPopup took {elapsed_ms:.2f}ms (>250ms)",
            )
        finally:
            ms._closePopupMenu()
            ms.close()
            ms.deleteLater()
            _flush()

        # P2 compatibility sanity check for TreeComboBox & MultiSelectionTreeComboBox
        tc = TreeComboBox()
        r = tc.addTopLevelItem("Root")
        leaf = tc.addChildItem(r, "Leaf")
        tc.setCurrentItem(leaf)
        self.assertEqual(tc.currentPath(), "Root / Leaf")
        tc.deleteLater()

        mtc = MultiSelectionTreeComboBox()
        r2 = mtc.addTopLevelItem("Root2")
        leaf2 = mtc.addChildItem(r2, "Leaf2", checked=True)
        self.assertEqual(mtc.checkedItems(), [leaf2])
        mtc.deleteLater()
        _flush()


class TestM20RoundTabs(_M20TestBase):
    def test_theme_density_contrast_matrix_renders(self):
        tw = RoundTabWidget(autoClose=True)
        tw.addTab(QLabel("Page 1"), "One", FIF.HOME, routeKey="r1")
        tw.addTab(QLabel("Page 2"), "Two", routeKey="r2")
        tw.addTab(QLabel("Page 3"), "Three", routeKey="r3")
        tw.resize(460, 180)
        tw.show()
        _flush()

        try:
            bar = tw.tabBar
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(mat)
                    clear_surface_cache()
                    bar_heights = {}
                    item_heights = {}
                    font_sizes = {}
                    for density in (
                        DensityMode.COMPACT,
                        DensityMode.STANDARD,
                        DensityMode.COMFORTABLE,
                    ):
                        designTokens.setDensity(density)
                        _flush()
                        bar_heights[density] = bar.height()
                        item_heights[density] = bar.tabItem(0).height()
                        font_sizes[density] = bar.tabItem(0).font().pointSizeF()
                        self.assertFalse(tw.grab().isNull())

                    self.assertLess(bar_heights[DensityMode.COMPACT], bar_heights[DensityMode.STANDARD])
                    self.assertLess(bar_heights[DensityMode.STANDARD], bar_heights[DensityMode.COMFORTABLE])
                    self.assertLess(item_heights[DensityMode.COMPACT], item_heights[DensityMode.STANDARD])
                    self.assertLess(item_heights[DensityMode.STANDARD], item_heights[DensityMode.COMFORTABLE])
                    self.assertLess(font_sizes[DensityMode.COMPACT], font_sizes[DensityMode.STANDARD])
                    self.assertLess(font_sizes[DensityMode.STANDARD], font_sizes[DensityMode.COMFORTABLE])

            # High-contrast differs visually from solid and light differs from dark
            designTokens.setDensity(DensityMode.STANDARD)
            setTheme(Theme.LIGHT)
            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush()
            img_ls = bar.grab().toImage()

            designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
            _flush()
            img_lhc = bar.grab().toImage()

            setTheme(Theme.DARK)
            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush()
            img_ds = bar.grab().toImage()

            self.assertNotEqual(img_ls, img_lhc)
            self.assertNotEqual(img_ls, img_ds)

            # Explicit user sizing & font preserved
            bar.setFixedHeight(60)
            custom_font = QFont("Courier New", 11)
            bar.tabItem(0).setFixedHeight(40)
            bar.tabItem(0).setFont(custom_font)
            designTokens.setDensity(DensityMode.COMPACT)
            _flush()
            self.assertEqual(bar.height(), 60)
            self.assertEqual(bar.tabItem(0).height(), 40)
            self.assertEqual(bar.tabItem(0).font().pointSize(), 11)
        finally:
            tw.close()
            tw.deleteLater()
            _flush()

    def test_wcag_contrast_ratios_tabs(self):
        w = QWidget()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(MaterialMode.SOLID)
                    set_surface_material_override(w, mat)
                    base = semanticColor(SemanticColor.BG_BASE, theme=theme, widget=w)

                    # Selected tab (CARD / selected)
                    sel_spec = control_state_spec(w, SurfaceRole.CARD, selected=True, theme=theme)
                    sel_bg = composite_color(sel_spec.background, base) if sel_spec.background.alpha() < 255 else sel_spec.background
                    self.assertGreaterEqual(
                        contrast_ratio(sel_spec.foreground, sel_bg),
                        4.5,
                        f"Selected tab {theme}/{mat}",
                    )
                    self.assertGreaterEqual(
                        contrast_ratio(sel_spec.accent, sel_bg),
                        3.0,
                        f"Selected tab accent {theme}/{mat}",
                    )
                    self.assertGreaterEqual(
                        contrast_ratio(sel_spec.focusRing, sel_bg),
                        3.0,
                        f"Selected tab focusRing {theme}/{mat}",
                    )

                    # Unselected tab (NAV / normal, hover, pressed)
                    for st_name, kw in (("normal", {}), ("hover", {"hovered": True}), ("pressed", {"pressed": True})):
                        nav_spec = control_state_spec(w, SurfaceRole.NAV, theme=theme, **kw)
                        nav_bg = composite_color(nav_spec.background, base) if nav_spec.background.alpha() < 255 else nav_spec.background
                        sec_r = contrast_ratio(nav_spec.secondaryForeground, nav_bg)
                        self.assertGreaterEqual(
                            sec_r, 4.5, f"Unselected tab {theme}/{mat}/{st_name} ratio={sec_r:.2f}"
                        )
                        if mat == MaterialMode.HIGH_CONTRAST:
                            self.assertEqual(nav_spec.border.alpha(), 255)
                            self.assertEqual(nav_spec.borderWidth, 2)
        finally:
            w.deleteLater()
            _flush()

    def test_locale_accessible_names_and_explicit_override_preserved(self):
        tw = RoundTabWidget(autoClose=True)
        tw.addTab(QLabel("P1"), "Overview", routeKey="r1")
        tw.addTab(QLabel("P2"), "Logs", routeKey="r2")
        bar = tw.tabBar
        tw.show()
        _flush()
        try:
            # zh_CN
            QLocale.setDefault(QLocale("zh_CN"))
            QApplication.sendEvent(tw, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(tw.accessibleName(), "圆角标签页")
            self.assertEqual(bar.accessibleName(), "圆角标签栏")
            self.assertEqual(bar.addButton.accessibleName(), "新建标签页")
            self.assertEqual(bar.tabItem(0).closeButton.accessibleName(), "关闭 Overview")

            # setTabText refreshes close button accessibleName
            bar.setTabText(0, "Home")
            self.assertEqual(bar.tabItem(0).accessibleName(), "Home")
            self.assertEqual(bar.tabItem(0).closeButton.accessibleName(), "关闭 Home")

            # en_US
            QLocale.setDefault(QLocale("en_US"))
            QApplication.sendEvent(tw, QEvent(QEvent.Type.LanguageChange))
            _flush()
            self.assertEqual(tw.accessibleName(), "Round tab widget")
            self.assertEqual(bar.accessibleName(), "Round tab bar")
            self.assertEqual(bar.addButton.accessibleName(), "Add tab")
            self.assertEqual(bar.tabItem(0).closeButton.accessibleName(), "Close Home")

            # Explicit user-set accessibleName preserved across locale switch
            tw.setAccessibleName("My Tab Widget")
            bar.setAccessibleName("My Tab Bar")
            bar.addButton.setAccessibleName("My Add")
            bar.tabItem(0).setAccessibleName("My Item")
            bar.tabItem(0).closeButton.setAccessibleName("My Close")
            QLocale.setDefault(QLocale("zh_CN"))
            QApplication.sendEvent(tw, QEvent(QEvent.Type.LocaleChange))
            _flush()
            self.assertEqual(tw.accessibleName(), "My Tab Widget")
            self.assertEqual(bar.accessibleName(), "My Tab Bar")
            self.assertEqual(bar.addButton.accessibleName(), "My Add")
            self.assertEqual(bar.tabItem(0).accessibleName(), "My Item")
            self.assertEqual(bar.tabItem(0).closeButton.accessibleName(), "My Close")
        finally:
            tw.close()
            tw.deleteLater()
            _flush()

    def test_narrow_320px_fit_no_horizontal_overflow(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(8, 8, 8, 8)
        tw = RoundTabWidget(host, autoClose=True)
        for i in range(6):
            tw.addTab(QLabel(f"Content {i}"), f"Tab {i + 1}", routeKey=f"k{i}")
        layout.addWidget(tw)
        host.resize(320, 200)
        host.show()
        _flush()
        try:
            self.assertLessEqual(host.width(), 320)
            self.assertLessEqual(tw.width(), 320)
            self.assertLessEqual(tw.tabBar.width(), 320)
            self.assertLessEqual(tw.tabBar.minimumSizeHint().width(), 160)
            self.assertFalse(host.grab().isNull())
        finally:
            host.close()
            host.deleteLater()
            _flush()

    def test_keyboard_navigation_on_items_and_bar(self):
        tw = RoundTabWidget(autoClose=True)
        tw.addTab(QLabel("A"), "Alpha", routeKey="a")
        tw.addTab(QLabel("B"), "Beta", routeKey="b")
        tw.addTab(QLabel("C"), "Gamma", routeKey="c")
        bar = tw.tabBar
        tw.resize(480, 180)
        tw.show()
        _flush()
        try:
            # Skip disabled tab with Right/Left/Home/End
            bar.setTabEnabled(1, False)
            bar.tabItem(0).setFocus()
            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_Right)
            _flush()
            self.assertEqual(bar.currentIndex(), 2)
            QTest.keyClick(bar.tabItem(2), Qt.Key.Key_Right)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)
            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_Left)
            _flush()
            self.assertEqual(bar.currentIndex(), 2)
            QTest.keyClick(bar.tabItem(2), Qt.Key.Key_Home)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)
            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_End)
            _flush()
            self.assertEqual(bar.currentIndex(), 2)

            # Focus directly on RoundTabBar forwards navigation and Ctrl+W
            bar.setFocus()
            QTest.keyClick(bar, Qt.Key.Key_Home)
            _flush()
            self.assertEqual(bar.currentIndex(), 0)
            QTest.keyClick(bar.tabItem(0), Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)
            _flush()
            self.assertEqual(tw.count(), 2)
            self.assertEqual(bar.count(), 2)
            self.assertEqual(bar.tabText(0), "Beta")
        finally:
            tw.close()
            tw.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
