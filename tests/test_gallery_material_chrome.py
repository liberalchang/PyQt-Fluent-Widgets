# coding:utf-8
"""Regression tests for Gallery sidebar and StatusBar material surface adaptation."""

from __future__ import annotations

import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QModelIndex, QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPalette, QRegion
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem, QVBoxLayout, QWidget

from examples.liber_gallery._sidebar_widgets import (
    CategoryTileButton,
    EntryItemDelegate,
    ROLE_DISPLAY_NAME,
    ROLE_IS_COMPOSITE,
    ROLE_KIND,
    ROLE_ORIGIN,
    origin_badge_colors,
)
from examples.liber_gallery.gallery_navigation import ITEMS
from examples.liber_gallery.gallery_sidebar import GallerySidebar
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from qfluentwidgets import (
    DensityMode,
    SemanticColor,
    StatusBar,
    Theme,
    colorToQss,
    designTokens,
    qconfig,
    semanticColor,
    setDensity,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.design_tokens import MaterialMode
from qfluentwidgets.common.material_surface import (
    clear_surface_cache,
    effects_allowed,
    surface_color,
    surface_spec,
)


_MODES = ("solid", "mica", "mica_alt", "acrylic", "high_contrast")
_TRANSLUCENT_MODES = ("mica", "mica_alt", "acrylic")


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
        self._win.setProperty("fluentEffectsAllowed", eff in _TRANSLUCENT_MODES)
        clear_surface_cache()
        self.resultChanged.emit(eff)

    def refresh(self):
        self.set_request(self._req)


def _extract_rule_bg(qss: str, selector: str) -> str:
    m = re.search(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", qss)
    if not m:
        raise AssertionError(f"Selector {selector!r} not found in QSS: {qss[:400]!r}")
    bm = re.search(r"background-color\s*:\s*([^;]+)", m.group(1), re.IGNORECASE)
    if not bm:
        raise AssertionError(f"background-color not found in rule {selector!r}: {m.group(1)!r}")
    return bm.group(1).strip()


def _extract_rule_decl(qss: str, selector: str) -> str:
    m = re.search(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", qss)
    if not m:
        raise AssertionError(f"Selector {selector!r} not found in QSS")
    return m.group(1)


def _render_to_transparent(widget: QWidget) -> QImage:
    img = QImage(widget.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    painter = QPainter(img)
    # Draw the widget's own paintEvent/stylesheet without Qt's default
    # DrawWindowBackground pass, which would fill the palette background and
    # mask transparent material surfaces.
    widget.render(painter, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    painter.end()
    return img


def _sample_widget(img: QImage, root: QWidget, target: QWidget, rx: float = 0.5, ry: float = 0.5) -> QColor:
    pt = target.mapTo(root, QPoint(int(target.width() * rx), int(target.height() * ry)))
    x = max(0, min(img.width() - 1, pt.x()))
    y = max(0, min(img.height() - 1, pt.y()))
    return img.pixelColor(x, y)


def _contrast_ratio(c1: QColor, c2: QColor) -> float:
    def _rel(c: QColor) -> float:
        def _ch(v: int) -> float:
            s = v / 255.0
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
        return 0.2126 * _ch(c.red()) + 0.7152 * _ch(c.green()) + 0.0722 * _ch(c.blue())

    l1, l2 = _rel(c1), _rel(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


class _StubModelIndex:
    def __init__(self, data_map):
        self._data_map = data_map

    def data(self, role=Qt.DisplayRole):
        return self._data_map.get(role)


class TestGalleryMaterialChrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self) -> None:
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

    def tearDown(self) -> None:
        designTokens.setMaterialMode(self._orig_mat)
        setDensity(self._orig_density)
        setThemeColor(self._orig_color)
        setTheme(self._orig_theme)
        clear_surface_cache()
        self.app.processEvents()

    # ------------------------------------------------------------------
    # 1. GallerySidebar QSS & surface_color contract across modes/themes
    # ------------------------------------------------------------------
    def test_sidebar_surfaces_match_material_contract_all_modes_and_themes(self) -> None:
        host = QWidget()
        host.resize(360, 720)
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        sidebar = GallerySidebar([{"id": "input", "label": "输入"}], total_items=10, parent=host)
        lay.addWidget(sidebar)
        host.show()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                bg_alt = colorToQss(semanticColor(SemanticColor.BG_ALT, theme, sidebar))
                for mode in _MODES:
                    host.setProperty("fluentMaterial", mode)
                    host.setProperty("fluentEffectsAllowed", mode in _TRANSLUCENT_MODES)
                    clear_surface_cache()
                    self.app.processEvents()

                    nav_c = surface_color(sidebar, "nav", "normal")
                    card_c = surface_color(sidebar, "card", "normal")
                    ss = sidebar.styleSheet()

                    sidebar_bg = _extract_rule_bg(ss, "#GallerySidebar")
                    filter_bg = _extract_rule_bg(ss, "#GalleryActiveFilterBar")

                    self.assertEqual(
                        sidebar_bg,
                        colorToQss(nav_c),
                        f"#GallerySidebar mismatch in {theme.name}/{mode}: {sidebar_bg} vs {colorToQss(nav_c)}",
                    )
                    self.assertEqual(
                        filter_bg,
                        colorToQss(card_c),
                        f"#GalleryActiveFilterBar mismatch in {theme.name}/{mode}: {filter_bg} vs {colorToQss(card_c)}",
                    )

                    if mode in _TRANSLUCENT_MODES:
                        self.assertTrue(effects_allowed(sidebar))
                        self.assertEqual(nav_c.alpha(), 0)
                        self.assertNotEqual(sidebar_bg, bg_alt)
                        self.assertLess(card_c.alpha(), 255)
                    else:
                        self.assertEqual(nav_c.alpha(), 255)
                        self.assertEqual(card_c.alpha(), 255)

                    if mode == "high_contrast":
                        self.assertIn("border-right: 2px solid", _extract_rule_decl(ss, "#GallerySidebar"))
                        self.assertIn("border: 2px solid", _extract_rule_decl(ss, "#GalleryActiveFilterBar"))
                        nav_spec = surface_spec(sidebar, "nav", "normal")
                        self.assertGreater(_contrast_ratio(nav_spec.background, nav_spec.foreground), 7.0)

            # Effects disabled overrides translucent mode to opaque fallback
            host.setProperty("fluentMaterial", "acrylic")
            host.setProperty("fluentEffectsAllowed", False)
            clear_surface_cache()
            self.app.processEvents()
            self.assertFalse(effects_allowed(sidebar))
            self.assertEqual(
                _extract_rule_bg(sidebar.styleSheet(), "#GallerySidebar"),
                colorToQss(surface_color(sidebar, "nav", "normal")),
            )
            self.assertEqual(surface_color(sidebar, "nav", "normal").alpha(), 255)
        finally:
            host.close()

    # ------------------------------------------------------------------
    # 2. Sidebar tiles, delegate rows, and origin badges transparency
    # ------------------------------------------------------------------
    def test_sidebar_widgets_tiles_delegate_and_badges_adapt_to_material(self) -> None:
        host = QWidget()
        host.resize(320, 200)
        tile = CategoryTileButton("ALL", "全部类别", "all", host)
        tile.setGeometry(10, 10, 150, 34)
        tile.setChecked(True)
        delegate = EntryItemDelegate(host)
        host.show()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mode in _MODES:
                    host.setProperty("fluentMaterial", mode)
                    host.setProperty("fluentEffectsAllowed", mode in _TRANSLUCENT_MODES)
                    clear_surface_cache()
                    self.app.processEvents()

                    # Origin badge alpha contract
                    for origin in ("official", "enhanced", "custom"):
                        bg, fg, bd = origin_badge_colors(origin, tile)
                        if mode in _TRANSLUCENT_MODES:
                            self.assertGreater(bg.alpha(), 0)
                            self.assertLess(bg.alpha(), 255, f"{origin} badge opaque in {theme.name}/{mode}")
                            self.assertLess(bd.alpha(), 255)
                        else:
                            # Blend of opaque surface with secondary/overlay color can
                            # land slightly under 255; solid mode must remain near-opaque.
                            self.assertGreaterEqual(bg.alpha(), 240, f"{origin} badge not opaque in {theme.name}/{mode}")
                        self.assertTrue(fg.isValid())
                        self.assertGreaterEqual(fg.alpha(), 140, f"{origin} badge text too transparent in {theme.name}/{mode}")

                    # Selected CategoryTileButton fill alpha on transparent canvas
                    tile_img = _render_to_transparent(tile)
                    tile_fill = tile_img.pixelColor(tile.width() - 36, 8)
                    if mode in _TRANSLUCENT_MODES:
                        self.assertGreater(tile_fill.alpha(), 0)
                        self.assertLess(tile_fill.alpha(), 255, f"Checked tile opaque in {theme.name}/{mode}")
                    else:
                        self.assertEqual(tile_fill.alpha(), 255, f"Checked tile not opaque in {theme.name}/{mode}")

                    # Selected EntryItemDelegate row fill alpha on transparent canvas
                    row_img = QImage(280, 40, QImage.Format_ARGB32_Premultiplied)
                    row_img.fill(QColor(0, 0, 0, 0))
                    p = QPainter(row_img)
                    opt = QStyleOptionViewItem()
                    opt.rect = QRect(0, 0, 280, 40)
                    opt.widget = host
                    opt.state = QStyle.State_Selected | QStyle.State_Enabled
                    idx = _StubModelIndex({
                        ROLE_DISPLAY_NAME: "示例控件",
                        ROLE_ORIGIN: "custom",
                        ROLE_KIND: "control",
                        ROLE_IS_COMPOSITE: False,
                    })
                    delegate.paint(p, opt, idx)
                    p.end()
                    row_fill = row_img.pixelColor(150, 8)
                    if mode in _TRANSLUCENT_MODES:
                        self.assertGreater(row_fill.alpha(), 0)
                        self.assertLess(row_fill.alpha(), 255, f"Selected row opaque in {theme.name}/{mode}")
                    else:
                        self.assertEqual(row_fill.alpha(), 255, f"Selected row not opaque in {theme.name}/{mode}")

                    # Left accent bar stays opaque
                    bar_px = row_img.pixelColor(5, 20)
                    self.assertEqual(bar_px.alpha(), 255)
        finally:
            host.close()

    # ------------------------------------------------------------------
    # 3. StatusBar painting, states, subscription, and lifecycle
    # ------------------------------------------------------------------
    def test_status_bar_material_painting_states_and_subscriptions(self) -> None:
        host = QWidget()
        host.resize(480, 80)
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        sb = StatusBar()  # created standalone to verify ParentChange re-subscription
        sb.setPersistentMessage("就绪")
        sep = sb.addSeparator(permanent=True)
        lay.addWidget(sb)  # triggers ParentChange
        host.show()
        try:
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                bg_alt = semanticColor(SemanticColor.BG_ALT, theme, sb)
                for mode in _MODES:
                    host.setProperty("fluentMaterial", mode)
                    host.setProperty("fluentEffectsAllowed", mode in _TRANSLUCENT_MODES)
                    clear_surface_cache()
                    self.app.processEvents()

                    sb.setEnabled(True)
                    img = _render_to_transparent(sb)
                    px = img.pixelColor(sb.width() - 24, sb.height() // 2)
                    top_border_px = img.pixelColor(sb.width() // 2, 0)
                    expected = surface_color(sb, "nav", "normal")

                    self.assertEqual(
                        px.getRgb(),
                        expected.getRgb(),
                        f"StatusBar bg mismatch in {theme.name}/{mode}: {px.getRgb()} vs {expected.getRgb()}",
                    )
                    if mode in _TRANSLUCENT_MODES:
                        self.assertEqual(px.alpha(), 0)
                        self.assertNotEqual(px.getRgb(), bg_alt.getRgb())
                    else:
                        self.assertEqual(px.alpha(), 255)

                    if mode == "high_contrast":
                        # 2px HC border spans y=0 and y=1
                        second_row_px = img.pixelColor(sb.width() // 2, 1)
                        self.assertEqual(top_border_px.alpha(), 255)
                        self.assertEqual(second_row_px.alpha(), 255)
                        fg = sb.messageLabel().palette().color(sb.messageLabel().foregroundRole())
                        self.assertGreater(_contrast_ratio(px, fg), 7.0)

                    # Disabled state remains readable / consistent with material mode
                    sb.setEnabled(False)
                    self.app.processEvents()
                    dis_img = _render_to_transparent(sb)
                    dis_px = dis_img.pixelColor(sb.width() - 24, sb.height() // 2)
                    if mode in _TRANSLUCENT_MODES:
                        self.assertEqual(dis_px.alpha(), 0)
                    elif mode == "high_contrast":
                        self.assertEqual(dis_px.alpha(), 255)
                    else:
                        self.assertEqual(dis_px.getRgb(), semanticColor(SemanticColor.BG_DISABLED, theme, sb).getRgb())
                    sb.setEnabled(True)

            # Subscription fires automatically on fluentMaterial property transitions
            calls = []
            orig_cb = sb._onTokensChanged

            def _spy():
                calls.append(host.property("fluentMaterial"))
                orig_cb()

            from qfluentwidgets.common.material_surface import (
                subscribe_material_surface,
                unsubscribe_material_surface,
            )

            unsubscribe_material_surface(sb, orig_cb)
            subscribe_material_surface(sb, _spy)
            for mode in ("mica", "acrylic", "high_contrast", "solid"):
                host.setProperty("fluentMaterial", mode)
                self.app.processEvents()
            self.assertEqual(calls, ["mica", "acrylic", "high_contrast", "solid"])

            # Theme & accent changes trigger repaint callback
            calls.clear()
            setTheme(Theme.DARK)
            self.app.processEvents()
            self.assertTrue(len(calls) >= 1)
            calls.clear()
            setThemeColor("#d83b01")
            self.app.processEvents()
            self.assertTrue(len(calls) >= 1)

            # Cleanup unsubscribes cleanly without errors
            unsubscribe_material_surface(sb, _spy)
            calls.clear()
            host.setProperty("fluentMaterial", "acrylic")
            self.app.processEvents()
            self.assertEqual(calls, [])
            self.assertIsNotNone(sep)
        finally:
            host.close()

    # ------------------------------------------------------------------
    # 4. Full LiberGalleryWindow pixel & controller integration check
    # ------------------------------------------------------------------
    def test_gallery_window_material_chrome_end_to_end_pixels(self) -> None:
        win = LiberGalleryWindow(
            initialEntryId="drawer-window/window-material",
            cacheMode="none",
            controllerFactory=_FakeMaterialController,
        )
        win.resize(1280, 820)
        win.show()
        ctrl = win.materialController()
        self.assertIsNotNone(ctrl)
        try:
            # Preserve the original parents and register all extended controls.
            self.assertEqual(len(ITEMS), 182 + 112)
            self.assertEqual(len({str(it["entryId"]) for it in ITEMS}), 53)

            # Show active filter bar so it participates in pixel checks
            win.sidebar.activeFilterLabel.setText("当前筛选：类别：窗口")
            win.sidebar.activeFilterBar.show()

            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mode in ("solid", "mica", "acrylic", "high_contrast"):
                    ctrl.set_request(mode)
                    self.app.processEvents()
                    self.app.processEvents()

                    img = _render_to_transparent(win)
                    param_px = _sample_widget(img, win, win.paramBar, 0.35, 0.5)
                    sidebar_px = _sample_widget(img, win, win.sidebar, 0.01, 0.5)
                    cat_vp_px = _sample_widget(img, win, win.sidebar.categoryGrid.viewport(), 0.95, 0.95)
                    list_vp_px = _sample_widget(img, win, win.sidebar.entryList.viewport(), 0.05, 0.98)
                    status_px = _sample_widget(img, win, win.statusBar, 0.9, 0.5)
                    filter_px = _sample_widget(img, win, win.sidebar.activeFilterBar, 0.92, 0.5)
                    tile_all = win.sidebar.categoryGrid.tileFor("ALL")
                    tile_px = _sample_widget(img, win, tile_all, 0.65, 0.25)

                    if mode in ("mica", "acrylic"):
                        for name, px in (
                            ("paramBar", param_px),
                            ("sidebar", sidebar_px),
                            ("categoryGrid.vp", cat_vp_px),
                            ("entryList.vp", list_vp_px),
                            ("statusBar", status_px),
                        ):
                            self.assertEqual(
                                px.alpha(),
                                0,
                                f"{name} remained opaque in {theme.name}/{mode}: {px.getRgb()}",
                            )
                        self.assertGreater(filter_px.alpha(), 0)
                        self.assertLess(filter_px.alpha(), 255)
                        self.assertGreater(tile_px.alpha(), 0)
                        self.assertLess(tile_px.alpha(), 255)
                    else:
                        for name, px in (
                            ("paramBar", param_px),
                            ("sidebar", sidebar_px),
                            ("statusBar", status_px),
                            ("activeFilterBar", filter_px),
                        ):
                            self.assertEqual(
                                px.alpha(),
                                255,
                                f"{name} was not opaque in {theme.name}/{mode}: {px.getRgb()}",
                            )
        finally:
            win.close()

    # ------------------------------------------------------------------
    # 5. Direct fluentMaterial property mutation without controller
    # ------------------------------------------------------------------
    def test_gallery_direct_property_change_syncs_sidebar_and_status_bar(self) -> None:
        win = LiberGalleryWindow(initialEntryId="drawer-window/window-material", cacheMode="none")
        win.resize(1280, 820)
        win.show()
        try:
            win.setProperty("fluentMaterial", "solid")
            win.setProperty("fluentEffectsAllowed", False)
            self.app.processEvents()
            self.assertEqual(
                _extract_rule_bg(win.sidebar.styleSheet(), "#GallerySidebar"),
                colorToQss(surface_color(win.sidebar, "nav", "normal")),
            )
            self.assertEqual(_render_to_transparent(win.statusBar).pixelColor(200, 15).alpha(), 255)

            win.setProperty("fluentMaterial", "acrylic")
            win.setProperty("fluentEffectsAllowed", True)
            self.app.processEvents()
            self.assertEqual(
                _extract_rule_bg(win.sidebar.styleSheet(), "#GallerySidebar"),
                colorToQss(surface_color(win.sidebar, "nav", "normal")),
            )
            self.assertEqual(surface_color(win.sidebar, "nav", "normal").alpha(), 0)
            self.assertEqual(_render_to_transparent(win.statusBar).pixelColor(200, 15).alpha(), 0)

            win.setProperty("fluentMaterial", "high_contrast")
            win.setProperty("fluentEffectsAllowed", False)
            self.app.processEvents()
            self.assertIn("border-right: 2px solid", _extract_rule_decl(win.sidebar.styleSheet(), "#GallerySidebar"))
            self.assertEqual(_render_to_transparent(win.statusBar).pixelColor(200, 15).alpha(), 255)
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
