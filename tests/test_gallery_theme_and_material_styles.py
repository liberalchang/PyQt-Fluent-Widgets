# coding:utf-8
"""Comprehensive regression tests for Gallery theme switching, scrollbars, and Fluent material styles."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt, Signal, QObject
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QScrollBar, QTableWidget, QWidget

from qfluentwidgets import (
    CardWidget,
    CheckBox,
    ComboBox,
    DensityMode,
    FluentWindow,
    InfoBar,
    LineEdit,
    MSFluentWindow,
    PushButton,
    SemanticColor,
    Slider,
    SplashScreen,
    SplitFluentWindow,
    SwitchButton,
    Theme,
    TopNavigationFluentWindow,
    designTokens,
    qconfig,
    semanticColor,
    setDensity,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.design_tokens import MaterialMode
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    clear_surface_cache,
    effects_allowed,
    surface_color,
    surface_spec,
)
from qfluentwidgets.common.theme_qss_adapter import (
    build_control_material_qss,
    build_data_grid_qss,
    build_scrollbar_qss,
)
from qfluentwidgets.components.dialog_box.mask_dialog_base import MaskDialogBase
from qfluentwidgets.components.material.acrylic_flyout import AcrylicFlyoutView
from qfluentwidgets.components.material.acrylic_menu import AcrylicMenuActionListWidget
from qfluentwidgets.components.material.acrylic_tool_tip import AcrylicToolTipContainer
from qfluentwidgets.components.theme_designer.designer_window import ThemeDesignerDialog
from qfluentwidgets.components.widgets.ai_cards import ApprovalCard, ToolCallCard
from qfluentwidgets.components.widgets.chat import CodeBlockWidget
from qfluentwidgets.components.widgets.diff_view import DiffView
from qfluentwidgets.components.widgets.flyout import FlyoutView
from qfluentwidgets.components.widgets.menu import RoundMenu
from qfluentwidgets.components.widgets.property_grid import PropertyGrid, PropertySpec, PropertyType
from qfluentwidgets.components.widgets.tool_tip import ToolTip
from qfluentwidgets.window.drawer_window import DrawerWindow
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.pages.window_material_page import (
    StandaloneFluentMaterialWindow,
    StandalonePlainMaterialWindow,
    WindowMaterialPage,
)


def _mean_luminance(img: QImage, x0: int, y0: int, x1: int, y1: int) -> float:
    x0 = max(0, min(img.width() - 1, x0))
    y0 = max(0, min(img.height() - 1, y0))
    x1 = max(x0 + 1, min(img.width(), x1))
    y1 = max(y0 + 1, min(img.height(), y1))
    step_x = max(1, (x1 - x0) // 24)
    step_y = max(1, (y1 - y0) // 24)
    total = 0.0
    n = 0
    for y in range(y0, y1, step_y):
        for x in range(x0, x1, step_x):
            c = img.pixelColor(x, y)
            if c.alpha() < 128:
                continue
            total += 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            n += 1
    return total / n if n else 0.0


def _widget_sample_lum(root: QWidget, target: QWidget, *, pad: int = 4) -> float:
    img = root.grab().toImage()
    tl = target.mapTo(root, QPoint(0, 0))
    return _mean_luminance(
        img,
        tl.x() + pad,
        tl.y() + pad,
        tl.x() + target.width() - pad,
        tl.y() + target.height() - pad,
    )


def _find_unstyled_scrollbars(root: QWidget, *, include_root: bool = False) -> list:
    bad = []
    for sb in root.findChildren(QScrollBar):
        try:
            if not sb.isVisible():
                continue
            if sb.orientation() == Qt.Horizontal and sb.height() <= 2:
                continue
            if sb.orientation() == Qt.Vertical and sb.width() <= 2:
                continue
            styled = False
            cur = sb
            while cur is not None and (include_root or cur is not root):
                if "QScrollBar" in cur.styleSheet():
                    styled = True
                    break
                if include_root and cur is root:
                    break
                cur = cur.parentWidget()
            if not styled:
                par = sb.parentWidget()
                pp = par.parentWidget() if par else None
                bad.append(
                    f"{type(pp).__name__ if pp else '?'}->{sb.orientation().name}({sb.width()}x{sb.height()})"
                )
        except RuntimeError:
            continue
    return bad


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


class TestGalleryThemeAndMaterialStyles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls._orig_config_dir = getattr(qconfig, "file", None)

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
        designTokens.setMaterialMode(self._orig_mat)
        setDensity(self._orig_density)
        setThemeColor(self._orig_color)
        setTheme(self._orig_theme)
        clear_surface_cache()
        self.app.processEvents()

    # ------------------------------------------------------------------
    # 1. WindowMaterialPage Light <-> Dark <-> Light roundtrip pixels
    # ------------------------------------------------------------------
    def test_window_material_page_dark_light_roundtrip_pixels(self):
        win = LiberGalleryWindow(cacheMode="none")
        win.resize(1280, 820)
        win.show()
        try:
            win.selectItem("drawer-window/window-material")
            self.app.processEvents()
            page = win._current_preview
            self.assertIsInstance(page, WindowMaterialPage)

            left_pane = page._left_host
            right_pane = page._right_host
            self.assertTrue(page.leftScroll.isTransparent())
            self.assertTrue(page.rightScroll.isTransparent())

            light_left = _widget_sample_lum(win, left_pane)
            light_right = _widget_sample_lum(win, right_pane)
            light_tbl = _widget_sample_lum(win, page.windowsTable.viewport())
            light_showcase_tbl = _widget_sample_lum(win, page.showcase.sampleTable.viewport())
            self.assertGreater(light_left, 200.0)
            self.assertGreater(light_right, 200.0)
            self.assertGreater(light_tbl, 200.0)

            # Switch to Dark WITHOUT recreating the page
            setTheme(Theme.DARK)
            self.app.processEvents()
            self.app.processEvents()

            dark_left = _widget_sample_lum(win, left_pane)
            dark_right = _widget_sample_lum(win, right_pane)
            dark_tbl = _widget_sample_lum(win, page.windowsTable.viewport())
            dark_showcase_tbl = _widget_sample_lum(win, page.showcase.sampleTable.viewport())

            self.assertLess(dark_left, 95.0, f"Left pane remained bright in dark mode: {dark_left:.1f}")
            self.assertLess(dark_right, 95.0, f"Right pane remained bright in dark mode: {dark_right:.1f}")
            self.assertLess(dark_tbl, 95.0, f"windowsTable remained bright in dark mode: {dark_tbl:.1f}")
            self.assertLess(dark_showcase_tbl, 95.0, f"sampleTable remained bright in dark mode: {dark_showcase_tbl:.1f}")

            # Verify no bright alternating row band inside MaterialShowcaseTable (sampled from rendered win)
            tbl = page.showcase.sampleTable
            win_img = win.grab().toImage()
            vp = tbl.viewport()
            for r in range(tbl.rowCount()):
                pt = vp.mapTo(win, QPoint(0, tbl.rowViewportPosition(r) + tbl.rowHeight(r) // 2))
                # Use median luminance across the row strip so white text glyphs don't mask row fill
                samples = []
                for sx in range(pt.x() + 6, min(win_img.width() - 1, pt.x() + vp.width() - 6), 4):
                    c = win_img.pixelColor(sx, max(0, min(win_img.height() - 1, pt.y())))
                    samples.append(0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue())
                samples.sort()
                med_lum = samples[len(samples) // 2] if samples else 0.0
                self.assertLess(med_lum, 95.0, f"Row {r} stayed light in dark mode: median_lum={med_lum:.1f}")

            # Roundtrip back to Light
            setTheme(Theme.LIGHT)
            self.app.processEvents()
            self.app.processEvents()
            rt_left = _widget_sample_lum(win, left_pane)
            rt_right = _widget_sample_lum(win, right_pane)
            self.assertGreater(rt_left, 200.0)
            self.assertGreater(rt_right, 200.0)
        finally:
            win.close()

    # ------------------------------------------------------------------
    # 2. LRU cache resyncs theme, accent, and density on return
    # ------------------------------------------------------------------
    def test_lru_cache_resyncs_cached_page_on_return(self):
        win = LiberGalleryWindow(cacheMode="lru", maxCachedPages=3)
        win.resize(1280, 820)
        win.show()
        try:
            # Lightweight page must be cached and resynced on return
            win.selectItem("property-grid")
            self.app.processEvents()
            first_pg = win._current_preview
            first_id = id(first_pg)
            self.assertGreater(_widget_sample_lum(win, first_pg), 200.0)

            win.selectItem("official-basic-input/push-button")
            self.app.processEvents()

            setTheme(Theme.DARK)
            setThemeColor("#d83b01")
            setDensity(DensityMode.COMPACT)
            self.app.processEvents()

            win.selectItem("property-grid")
            self.app.processEvents()
            self.app.processEvents()

            reused = win._current_preview
            self.assertEqual(id(reused), first_id)
            self.assertLess(_widget_sample_lum(win, reused), 95.0)
            bad_sb = _find_unstyled_scrollbars(reused)
            self.assertEqual(bad_sb, [], f"LRU reused property-grid has unstyled scrollbars: {bad_sb}")

            # Window material page has _disable_gallery_cache=True; verify fresh dark + accent reload
            win.selectItem("drawer-window/window-material")
            self.app.processEvents()
            wm_page = win._current_preview
            self.assertLess(_widget_sample_lum(win, wm_page._left_host), 95.0)
            self.assertLess(_widget_sample_lum(win, wm_page._right_host), 95.0)
            expected_accent = semanticColor(SemanticColor.ACCENT, Theme.DARK, wm_page).name().lower()
            self.assertIn(expected_accent, wm_page.showcase.styleSheet().lower())
        finally:
            win.close()

    # ------------------------------------------------------------------
    # 3. Scrollbars styled across dark-mode Gallery pages & widgets
    # ------------------------------------------------------------------
    def test_scrollbars_styled_in_dark_mode(self):
        # Standalone widget checks (always force scrollbar overflow)
        code = CodeBlockWidget("python", "\n".join(f"line_{i} = 'very_long_value_' * 10" for i in range(40)))
        diff = DiffView(
            "--- a/foo.py\n+++ b/foo.py\n@@ -1,20 +1,20 @@\n"
            + "\n".join(f"-old_{i}\n+new_{i}" for i in range(25))
        )
        tool = ToolCallCard("test_tool", arguments="\n".join(f'"k{i}": {i}' for i in range(20)), result="\n".join(f"res_{i}" for i in range(20)), expanded=True)
        approval = ApprovalCard("审批标题", details="\n".join(f"detail_{i}" for i in range(20)))
        pg = PropertyGrid()
        for i in range(30):
            pg.addProperty(PropertySpec(key=f"p{i}", name=f"属性 {i}", value=f"v{i}", valueType=PropertyType.TEXT))
        pg.resize(320, 200)

        setTheme(Theme.DARK)
        self.app.processEvents()
        for name, widget in (
            ("CodeBlockWidget", code),
            ("DiffView", diff),
            ("ToolCallCard", tool),
            ("ApprovalCard", approval),
            ("PropertyGrid", pg),
        ):
            widget.show()
            self.app.processEvents()
            bad = _find_unstyled_scrollbars(widget, include_root=True)
            self.assertEqual(bad, [], f"{name} has unstyled native scrollbars: {bad}")
            self.assertIn("QScrollBar", widget.styleSheet() + (pg._scrollArea.styleSheet() if name == "PropertyGrid" else ""))
            widget.close()

        # Gallery pages check
        win = LiberGalleryWindow(cacheMode="none")
        win.resize(1280, 820)
        win.show()
        try:
            for iid in (
                "chat-native/chat-conversation-view",
                "ai-cards-diff/diff-view",
                "ai-cards-diff/tool-call-card",
                "scene-property-panel",
                "scene-viewer-page",
                "vispy-2d-3d-drawing/drawing-view-workbench",
                "vispy-2d-3d-drawing/drawing-view-workbench-blank",
                "property-grid",
            ):
                setTheme(Theme.LIGHT)
                win.selectItem(iid)
                self.app.processEvents()
                setTheme(Theme.DARK)
                self.app.processEvents()
                bad = _find_unstyled_scrollbars(win.previewHolder)
                self.assertEqual(bad, [], f"{iid} has unstyled scrollbars in dark mode: {bad}")
        finally:
            win.close()

    # ------------------------------------------------------------------
    # 4. Material modes, effects gating, high-contrast 2px borders
    # ------------------------------------------------------------------
    def test_material_modes_roles_states_and_high_contrast(self):
        host = QWidget()
        host.resize(600, 400)
        ctrl = _FakeMaterialController(host)

        for mode in ("solid", "mica", "mica_alt", "acrylic", "high_contrast"):
            ctrl.set_request(mode)
            eff_fx = effects_allowed(host)
            if mode in ("mica", "mica_alt", "acrylic"):
                self.assertTrue(eff_fx, f"Expected effects allowed for {mode}")
            else:
                self.assertFalse(eff_fx, f"Expected effects blocked for {mode}")
            for role in SurfaceRole:
                for state in SurfaceState:
                    spec = surface_spec(host, role, state)
                    self.assertTrue(spec.background.isValid())
                    self.assertTrue(spec.foreground.isValid())
                    if mode == "high_contrast":
                        self.assertEqual(spec.borderWidth, 2, f"HC borderWidth must be 2 for {role}/{state}")
                        self.assertEqual(spec.background.alpha(), 255, f"HC must be opaque for {role}/{state}")

        # Verify effects gate forces opaque fallback even when material=mica
        ctrl.set_request("mica")
        mica_card = surface_color(host, SurfaceRole.CARD, SurfaceState.NORMAL)
        host.setProperty("fluentEffectsAllowed", False)
        clear_surface_cache()
        self.assertFalse(effects_allowed(host))
        fallback_card = surface_color(host, SurfaceRole.CARD, SurfaceState.NORMAL)
        self.assertEqual(fallback_card.alpha(), 255)
        self.assertNotEqual(mica_card.alpha(), fallback_card.alpha() - 1)  # sanity valid colors

        # Verify P1 popups render 2px border in high contrast
        ctrl.set_request("high_contrast")
        tip = ToolTip("HC tip", host)
        tip._syncPopupSurface()
        self.assertIn("border: 2px solid", tip.container.styleSheet())

        menu = RoundMenu(parent=host)
        menu._syncPopupSurface()
        self.assertIn("border: 2px solid", menu.view.styleSheet())

        dlg_content = QWidget()
        dlg = MaskDialogBase(host)
        dlg._syncPopupSurface()
        self.assertIn("border: 2px solid", dlg.widget.styleSheet())

        # Control QSS contains focus/error/disabled states and HC border
        qss = build_control_material_qss(host)
        self.assertIn(":focus", qss)
        self.assertIn(":disabled", qss)
        self.assertIn('fluentError="true"', qss)
        self.assertIn("border: 2px solid", qss)

        # Data grid QSS includes alternating row color & scrollbar rules
        grid_qss = build_data_grid_qss(host)
        self.assertIn("alternate-background-color", grid_qss)
        self.assertIn("QScrollBar:vertical", grid_qss)
        self.assertIn("QTableCornerButton::section", grid_qss)

        # Scrollbar QSS adapts to high contrast
        sb_hc = build_scrollbar_qss(host)
        self.assertIn("QScrollBar:vertical", sb_hc)
        self.assertIn("QScrollBar:horizontal", sb_hc)
        self.assertIn("border: 1px solid", sb_hc)

        for w in (tip, menu, dlg, host):
            w.close()

    # ------------------------------------------------------------------
    # 5. Second-level entries & standalone windows roundtrip
    # ------------------------------------------------------------------
    def test_second_level_entries_theme_roundtrip(self):
        win = LiberGalleryWindow(cacheMode="none")
        win.resize(1280, 820)
        win.show()
        try:
            for iid in (
                "file-manager-page/paged-data-workspace",
                "fluent-dock-widget/multi-doc-workspace",
                "scene-viewer-page/pointcloud-streaming",
                "scene-viewer-page/surface-picking",
                "scene-viewer-page/scene-project",
                "assistant-panel/multi-conversation",
                "drawer-window/drawer-window",
                "drawer-window/window-material",
                "official-windows/ms-fluent-window",
                "official-windows/split-fluent-window",
                "official-windows/splash-screen",
                "top-navigation-window",
                "hybrid-window",
            ):
                setTheme(Theme.LIGHT)
                win.selectItem(iid)
                self.app.processEvents()
                light_lum = _mean_luminance(win.previewHolder.grab().toImage(), 0, 0, win.previewHolder.width(), win.previewHolder.height())

                setTheme(Theme.DARK)
                self.app.processEvents()
                dark_lum = _mean_luminance(win.previewHolder.grab().toImage(), 0, 0, win.previewHolder.width(), win.previewHolder.height())

                self.assertGreater(light_lum - dark_lum, 100.0, f"{iid} failed light->dark delta: light={light_lum:.1f}, dark={dark_lum:.1f}")
        finally:
            win.close()

    def test_fluent_window_theme_does_not_revert_on_next_animation_tick(self):
        window = FluentWindow()
        try:
            window.show()
            self.app.processEvents()
            for theme in (Theme.DARK, Theme.LIGHT):
                setTheme(theme)
                expected = window._normalBackgroundColor()
                self.assertEqual(window.backgroundColor, expected)
                # Simulate the next timer tick without relying on machine load.
                animation = window.backgroundColorAni
                if animation.state() == animation.State.Running:
                    animation.setCurrentTime(1)
                self.assertEqual(window.backgroundColor, expected)
        finally:
            window.close()
            window.deleteLater()

    def test_standalone_windows_theme_roundtrip(self):
        ctors = [
            ("StandaloneFluentMaterialWindow", StandaloneFluentMaterialWindow),
            ("StandalonePlainMaterialWindow", StandalonePlainMaterialWindow),
            ("FluentWindow", FluentWindow),
            ("MSFluentWindow", MSFluentWindow),
            ("SplitFluentWindow", SplitFluentWindow),
            ("TopNavigationFluentWindow", TopNavigationFluentWindow),
            ("DrawerWindow", DrawerWindow),
            ("ThemeDesignerDialog", ThemeDesignerDialog),
        ]
        for name, ctor in ctors:
            setTheme(Theme.LIGHT)
            w = ctor()
            w.resize(960, 640)
            w.show()
            self.app.processEvents()
            light_lum = _mean_luminance(w.grab().toImage(), 40, 60, 300, 260)

            setTheme(Theme.DARK)
            self.app.processEvents()
            dark_lum = _mean_luminance(w.grab().toImage(), 40, 60, 300, 260)

            self.assertGreater(
                light_lum - dark_lum,
                80.0,
                f"{name} did not darken properly: light={light_lum:.1f}, dark={dark_lum:.1f}",
            )
            if name == "ThemeDesignerDialog":
                self.assertIn("alternate-background-color", w.designer.styleSheet())
                self.assertIn("QScrollBar:vertical", w.designer.styleSheet())
            if hasattr(w, "cleanup"):
                w.cleanup()
            w.close()
            self.app.processEvents()

        # SplashScreen repaints when theme toggles while visible
        setTheme(Theme.LIGHT)
        splash = SplashScreen(":/qfluentwidgets/images/logo.png")
        splash.resize(400, 300)
        splash.show()
        self.app.processEvents()
        l_lum = _mean_luminance(splash.grab().toImage(), 10, 60, 80, 120)
        setTheme(Theme.DARK)
        self.app.processEvents()
        d_lum = _mean_luminance(splash.grab().toImage(), 10, 60, 80, 120)
        self.assertGreater(l_lum - d_lum, 150.0, f"SplashScreen failed theme switch: light={l_lum:.1f}, dark={d_lum:.1f}")
        splash.close()


if __name__ == "__main__":
    unittest.main()
