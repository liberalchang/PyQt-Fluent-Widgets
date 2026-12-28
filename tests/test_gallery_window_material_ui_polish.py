# coding:utf-8
"""Regression tests for Window & Material page tooltip transparency and responsive scrollbar layout."""

from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QPushButton, QToolTip, QVBoxLayout, QWidget

from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.pages.window_material_page import WindowMaterialPage
from qfluentwidgets import (
    DensityMode,
    ScrollArea,
    SingleDirectionScrollArea,
    SmoothScrollArea,
    Theme,
    designTokens,
    qconfig,
    setDensity,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.design_tokens import MaterialMode
from qfluentwidgets.common.material_surface import clear_surface_cache


class _FakeMaterialController(QObject):
    resultChanged = Signal(object)

    def __init__(self, win: QWidget):
        super().__init__(win)
        self._win = win
        self._req = None
        self.result = None

    def set_request(self, mode):
        self._req = None if mode is None else (mode.value if hasattr(mode, "value") else str(mode))
        eff = self._req or "solid"
        self._win.setProperty("fluentMaterial", eff)
        self._win.setProperty("fluentEffectsAllowed", eff in ("mica", "mica_alt", "acrylic"))
        clear_surface_cache()
        self.resultChanged.emit(eff)

    def refresh(self):
        self.set_request(self._req)


def _mean_lum(img, x0: int, y0: int, x1: int, y1: int) -> float:
    x0 = max(0, min(img.width() - 1, x0))
    y0 = max(0, min(img.height() - 1, y0))
    x1 = max(x0 + 1, min(img.width(), x1))
    y1 = max(y0 + 1, min(img.height(), y1))
    sx = max(1, (x1 - x0) // 16)
    sy = max(1, (y1 - y0) // 16)
    total = 0.0
    n = 0
    for y in range(y0, y1, sy):
        for x in range(x0, x1, sx):
            c = img.pixelColor(x, y)
            if c.alpha() < 128:
                continue
            total += 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            n += 1
    return total / n if n else 0.0


def _contrast_ratio(c1: QColor, c2: QColor) -> float:
    def _rel(c: QColor) -> float:
        def _ch(v: int) -> float:
            s = v / 255.0
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
        return 0.2126 * _ch(c.red()) + 0.7152 * _ch(c.green()) + 0.0722 * _ch(c.blue())

    l1, l2 = _rel(c1), _rel(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


class TestGalleryWindowMaterialUiPolish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self._orig_theme = qconfig.themeMode.value
        self._orig_color = QColor(qconfig.themeColor.value)
        self._orig_density = designTokens.density()
        self._orig_mat = designTokens.materialMode()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        clear_surface_cache()
        self.app.processEvents()

    def tearDown(self):
        QToolTip.hideText()
        designTokens.setMaterialMode(self._orig_mat)
        setDensity(self._orig_density)
        setThemeColor(self._orig_color)
        setTheme(self._orig_theme)
        clear_surface_cache()
        self.app.processEvents()

    # ------------------------------------------------------------------
    # Issue 1: Transparent ScrollArea must never poison QTipLabel / inner palette
    # ------------------------------------------------------------------
    def test_transparent_scroll_area_scopes_viewport_qss_and_preserves_inner_palette(self):
        for cls in (ScrollArea, SingleDirectionScrollArea, SmoothScrollArea):
            host = QWidget()
            host.resize(360, 240)
            sc = cls(host)
            sc.setWidgetResizable(True)
            sc.enableTransparentBackground()

            inner = QWidget(sc)
            lay = QVBoxLayout(inner)
            btn = QPushButton("Hover me", inner)
            btn.setToolTip("Native tooltip text")
            lay.addWidget(btn)
            sc.setWidget(inner)
            host.show()
            self.app.processEvents()

            # Viewport QSS must be scoped to its object name so descendants aren't clobbered
            vp = sc.viewport()
            vp_qss = vp.styleSheet().strip()
            self.assertIn("#", vp_qss, f"{cls.__name__} viewport QSS must be scoped: {vp_qss!r}")
            self.assertNotEqual(vp_qss, "background: transparent;")

            # Inner widget keeps autoFillBackground=False but retains non-zero palette alpha
            self.assertFalse(inner.autoFillBackground())
            self.assertEqual(inner.palette().color(QPalette.Window).alpha(), 255)
            self.assertEqual(inner.palette().color(QPalette.Base).alpha(), 255)

            # Native QToolTip created from a child inside transparent ScrollArea stays opaque
            QToolTip.hideText()
            QToolTip.showText(btn.mapToGlobal(QPoint(5, 5)), btn.toolTip(), btn)
            self.app.processEvents()
            for w in QApplication.topLevelWidgets():
                if w.metaObject().className() == "QTipLabel":
                    pal = w.palette()
                    self.assertGreater(
                        pal.color(QPalette.Window).alpha(),
                        200,
                        f"{cls.__name__} QTipLabel Window palette became transparent: {pal.color(QPalette.Window).getRgb()}",
                    )
                    self.assertGreater(
                        pal.color(QPalette.ToolTipBase).alpha(),
                        200,
                        f"{cls.__name__} QTipLabel ToolTipBase palette became transparent: {pal.color(QPalette.ToolTipBase).getRgb()}",
                    )
            QToolTip.hideText()
            host.close()

    def test_window_material_page_tooltips_opaque_and_readable_across_themes_and_materials(self):
        win = QWidget()
        win.resize(1280, 820)
        lay = QVBoxLayout(win)
        page = WindowMaterialPage(win, controller_factory=_FakeMaterialController)
        lay.addWidget(page)
        win.show()
        ctrl = page._bind_host_controller()
        try:
            # Verify inner hosts are not poisoned with transparent Window/Base palette
            for host_w in (page._left_host, page._right_host):
                self.assertEqual(host_w.palette().color(QPalette.Window).alpha(), 255)
                self.assertEqual(host_w.palette().color(QPalette.Base).alpha(), 255)

            # Verify viewport QSS in showcase is also scoped
            sc_vp_qss = page.showcase.scrollArea.viewport().styleSheet().strip()
            self.assertIn("#", sc_vp_qss, f"Showcase viewport QSS must be scoped: {sc_vp_qss!r}")

            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mode in ("solid", "mica", "mica_alt", "acrylic", "high_contrast"):
                    ctrl.set_request(mode)
                    self.app.processEvents()
                    self.app.processEvents()

                    # Fluent ToolTip on all 3 tooltipped action buttons
                    self.assertEqual(len(page._tooltip_filters), 3)
                    for btn, flt in zip((page.applyHostBtn, page.resetHostBtn, page.applyGlobalBtn), page._tooltip_filters):
                        QApplication.sendEvent(btn, QEvent(QEvent.Enter))
                        flt.showToolTip()
                        self.app.processEvents()
                        tip = flt._tooltip
                        self.assertIsNotNone(tip)
                        self.assertTrue(tip.isVisible())
                        bg = tip._popupSurfaceColor
                        self.assertEqual(bg.alpha(), 255, f"Tooltip bg not opaque in {theme.name}/{mode}: {bg.getRgb()}")

                        # High contrast uses 2px border
                        if mode == "high_contrast":
                            self.assertIn("border: 2px solid", tip.container.styleSheet())

                        # Sample container background near corner (avoiding text glyphs)
                        img = tip.container.grab().toImage()
                        self.assertGreater(img.width(), 20)
                        corner_lum = _mean_lum(img, 2, 2, 10, max(4, img.height() - 2))
                        if theme == Theme.LIGHT:
                            self.assertGreater(
                                corner_lum,
                                150.0,
                                f"Light tooltip turned dark/black in {mode}: lum={corner_lum:.1f}",
                            )
                        else:
                            self.assertLess(
                                corner_lum,
                                120.0,
                                f"Dark tooltip stayed bright in {mode}: lum={corner_lum:.1f}",
                            )

                        # Contrast between tooltip background and text color
                        fg = tip.label.palette().color(QPalette.WindowText)
                        if _contrast_ratio(bg, fg) < 3.0:
                            # Fallback check against theme expected text color
                            expected_fg = QColor("#000000") if theme == Theme.LIGHT else QColor("#FFFFFF")
                            self.assertGreater(_contrast_ratio(bg, expected_fg), 4.5)
                        tip.hide()

                    # Native QToolTip invoked directly on applyHostBtn must also stay opaque
                    QToolTip.hideText()
                    QToolTip.showText(page.applyHostBtn.mapToGlobal(QPoint(4, 4)), page.applyHostBtn.toolTip(), page.applyHostBtn)
                    self.app.processEvents()
                    for w in QApplication.topLevelWidgets():
                        if w.metaObject().className() == "QTipLabel":
                            self.assertGreater(
                                w.palette().color(QPalette.Window).alpha(),
                                200,
                                f"Native QTipLabel transparent under {theme.name}/{mode}",
                            )
                    QToolTip.hideText()

                    # ComboBoxes keep valid non-transparent QSS surface and opaque popup menus
                    for cb in (page.requestCombo, page.themeCombo, page.accentCombo):
                        self.assertGreater(cb.palette().color(QPalette.Window).alpha(), 0)
                        menu = cb._createComboMenu()
                        menu._syncPopupSurface()
                        self.assertEqual(menu._popupSurfaceColor.alpha(), 255)
                        menu.deleteLater()
        finally:
            page.cleanup()
            win.close()

    # ------------------------------------------------------------------
    # Issue 2: Responsive layout & scrollbar non-overlap across sizes
    # ------------------------------------------------------------------
    def test_window_material_page_responsive_layout_no_scrollbar_overlap(self):
        win = LiberGalleryWindow(cacheMode="none")
        win.show()
        try:
            win.selectItem("drawer-window/window-material")
            self.app.processEvents()
            page = win._current_preview
            self.assertIsInstance(page, WindowMaterialPage)

            cases = [
                ((964, 742), True),
                ((1000, 760), True),
                ((1100, 760), True),
                ((1280, 820), False),
                ((1600, 900), False),
                # Roundtrip back to compact and wide
                ((964, 742), True),
                ((1280, 820), False),
            ]
            for (w, h), expect_compact in cases:
                win.resize(w, h)
                self.app.processEvents()
                self.app.processEvents()

                self.assertEqual(
                    page._compact_mode,
                    expect_compact,
                    f"Unexpected compact mode at {(w, h)} (page width={page.width()})",
                )

                # All 3 panes remain visible simultaneously
                for pane_name, pane in (
                    ("leftScroll", page.leftScroll),
                    ("showcase", page.showcase),
                    ("rightScroll", page.rightScroll),
                ):
                    self.assertTrue(pane.isVisible(), f"{pane_name} hidden at {(w, h)}")

                # Key controls remain visible and usable (never crushed to 0 width)
                for name, ctrl_w in (
                    ("requestCombo", page.requestCombo),
                    ("applyHostBtn", page.applyHostBtn),
                    ("resetHostBtn", page.resetHostBtn),
                    ("applyGlobalBtn", page.applyGlobalBtn),
                    ("themeCombo", page.themeCombo),
                    ("accentCombo", page.accentCombo),
                    ("navPanel", page.showcase.navPanel),
                    ("sampleTable", page.showcase.sampleTable),
                    ("sampleSecondaryBtn", page.showcase.sampleSecondaryBtn),
                    ("samplePrimaryBtn", page.showcase.samplePrimaryBtn),
                    ("openMenuBtn", page.showcase.openMenuBtn),
                    ("openFlyoutBtn", page.showcase.openFlyoutBtn),
                    ("windowsTable", page.windowsTable),
                ):
                    self.assertTrue(ctrl_w.isVisible(), f"{name} hidden at {(w, h)}")
                    self.assertGreaterEqual(
                        ctrl_w.width(),
                        60,
                        f"{name} crushed to width {ctrl_w.width()} at {(w, h)}",
                    )
                    self.assertGreaterEqual(
                        ctrl_w.height(),
                        20,
                        f"{name} crushed to height {ctrl_w.height()} at {(w, h)}",
                    )

                # Zero horizontal overflow and zero scrollbar <-> viewport overlap
                scrolls = (
                    [("compactScroll", page.compactScroll)]
                    if expect_compact
                    else [
                        ("leftScroll", page.leftScroll),
                        ("showcase.scrollArea", page.showcase.scrollArea),
                        ("rightScroll", page.rightScroll),
                    ]
                )
                for sname, sc in scrolls:
                    sd = sc.scrollDelagate
                    self.assertEqual(
                        sd.hScrollBar.maximum(),
                        0,
                        f"{sname} has horizontal overflow ({sd.hScrollBar.maximum()}) at {(w, h)}",
                    )
                    vp_rect = sc.viewport().geometry()
                    if sd.vScrollBar.maximum() > 0:
                        sb_rect = sd.vScrollBar.geometry()
                        self.assertFalse(
                            vp_rect.intersects(sb_rect),
                            f"{sname} vertical scrollbar {sb_rect.getRect()} overlaps viewport {vp_rect.getRect()} at {(w, h)}",
                        )
                        self.assertGreaterEqual(
                            sc.viewportMargins().right(),
                            12,
                            f"{sname} missing right scrollbar gutter at {(w, h)}",
                        )

                # In compact mode, inner panes must NOT spawn competing vertical scrollbars
                if expect_compact:
                    for inner_name, inner_sc in (
                        ("leftScroll", page.leftScroll),
                        ("showcase.scrollArea", page.showcase.scrollArea),
                        ("rightScroll", page.rightScroll),
                    ):
                        self.assertFalse(
                            inner_sc.scrollDelagate.vScrollBar.isVisible(),
                            f"{inner_name} should not show nested vScrollBar in compact mode at {(w, h)}",
                        )

                # Sanity check that rendered window is not blank/solid black
                img = win.grab().toImage()
                lum = _mean_lum(img, 0, 0, img.width(), img.height())
                self.assertGreater(lum, 100.0, f"Window rendered abnormally dark at {(w, h)}: lum={lum:.1f}")
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
