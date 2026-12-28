# coding:utf-8
"""Stage 3 regression tests for material_surface, theme_qss_adapter, P0 containers, and P1 controls."""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import (
    MaterialMode,
    SemanticColor,
    designTokens,
    resetDesignTokens,
    setMaterialMode,
    setWidgetMaterialMode,
    setWidgetSemanticColor,
)
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    clear_surface_cache,
    control_state_spec,
    effective_material,
    effects_allowed,
    has_user_custom_qss,
    is_high_contrast,
    set_surface_material_override,
    surface_cache_stats,
    surface_color,
    surface_spec,
)
from qfluentwidgets.common.style_sheet import setCustomStyleSheet, setTheme, setThemeColor
from qfluentwidgets.common.theme_qss_adapter import (
    ThemeQssAdapter,
    build_control_material_qss,
    build_material_surface_qss,
)
from qfluentwidgets.components.navigation import (
    NavigationBar,
    NavigationDisplayMode,
    NavigationPanel,
    SegmentedWidget,
    TopNavigationBar,
)
from qfluentwidgets.components.settings import ExpandSettingCard, SettingCard
from qfluentwidgets.components.widgets.button import (
    PrimaryPushButton,
    PushButton,
    RadioButton,
    ToggleButton,
    ToolButton,
)
from qfluentwidgets.components.widgets.card_widget import (
    CardSeparator,
    CardWidget,
    ElevatedCardWidget,
    SimpleCardWidget,
)
from qfluentwidgets.components.widgets.check_box import CheckBox
from qfluentwidgets.components.widgets.combo_box import ComboBox, EditableComboBox
from qfluentwidgets.components.widgets.info_bar import InfoBar, InfoBarIcon, InfoBarPosition
from qfluentwidgets.components.widgets.line_edit import LineEdit, SearchLineEdit
from qfluentwidgets.components.widgets.scroll_area import (
    ScrollArea,
    SingleDirectionScrollArea,
    SmoothScrollArea,
)
from qfluentwidgets.components.widgets.slider import Slider
from qfluentwidgets.components.widgets.switch_button import SwitchButton
from qfluentwidgets.components.widgets.tab_view import TabBar
from qfluentwidgets.window.stacked_widget import StackedWidget


def _flush():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _render_widget(widget: QWidget, bg: QColor = QColor(0, 0, 0, 0)) -> QImage:
    img = QImage(max(1, widget.width()), max(1, widget.height()), QImage.Format_ARGB32_Premultiplied)
    img.fill(bg)
    widget.render(img)
    return img


class TestMaterialSurfaceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        clear_surface_cache()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        clear_surface_cache()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        _flush()

    def test_01_surface_roles_states_and_conservative_fallback(self):
        win = QWidget()
        child = QWidget(win)

        # No controller / no fluentMaterial => conservative solid fallback
        self.assertEqual(effective_material(child), "solid")
        self.assertFalse(effects_allowed(child))

        all_roles = ("base", "nav", "content", "card", "input", "popup", "data")
        all_states = ("normal", "hover", "pressed", "focus", "selected", "disabled", "error")

        for mat in ("solid", "mica", "mica_alt", "acrylic", "high_contrast"):
            win.setProperty("fluentMaterial", mat)
            self.assertEqual(effective_material(child), mat)
            self.assertEqual(effects_allowed(child), mat in ("mica", "mica_alt", "acrylic"))
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme, save=False)
                for role in all_roles:
                    for state in all_states:
                        c = surface_color(child, role, state)
                        self.assertIsInstance(c, QColor)
                        self.assertTrue(c.isValid(), f"Invalid color for {mat}/{theme}/{role}/{state}")

        # Verify translucent vs solid alpha distinction on content & card
        setTheme(Theme.LIGHT, save=False)
        win.setProperty("fluentMaterial", "mica")
        self.assertLess(surface_color(child, "content").alpha(), 255)
        self.assertLess(surface_color(child, "card").alpha(), 255)
        self.assertEqual(surface_color(child, "base").alpha(), 0)
        self.assertEqual(surface_color(child, "nav").alpha(), 0)

        win.setProperty("fluentMaterial", "solid")
        self.assertEqual(surface_color(child, "content").alpha(), 255)
        self.assertEqual(surface_color(child, "card").alpha(), 255)
        self.assertEqual(surface_color(child, "popup").alpha(), 255)

        # Invalid role/state raises ValueError
        with self.assertRaises(ValueError):
            surface_color(child, "unknown_role")
        with self.assertRaises(ValueError):
            surface_color(child, "card", "unknown_state")

        win.deleteLater()

    def test_02_host_restrictions_high_contrast_and_subtree_isolation(self):
        win = QWidget()
        win.setProperty("fluentMaterial", "mica")
        sub = QWidget(win)
        sub_child = QWidget(sub)
        sibling = QWidget(win)

        # Host restriction disables effects without changing window mode string
        win.setProperty("fluentEffectsAllowed", False)
        self.assertFalse(effects_allowed(sibling))
        self.assertEqual(surface_color(sibling, "card").alpha(), 255)  # opaque fallback
        win.setProperty("fluentEffectsAllowed", True)
        self.assertTrue(effects_allowed(sibling))

        # Subtree override via helper affects only subtree, never mutates window
        set_surface_material_override(sub, "solid")
        self.assertEqual(effective_material(sub_child), "solid")
        self.assertFalse(effects_allowed(sub_child))
        self.assertEqual(effective_material(sibling), "mica")
        self.assertTrue(effects_allowed(sibling))
        self.assertEqual(win.property("fluentMaterial"), "mica")

        # Subtree high contrast via designTokens affects only subtree
        set_surface_material_override(sub, None)
        setWidgetMaterialMode(sub, MaterialMode.HIGH_CONTRAST)
        self.assertTrue(is_high_contrast(sub_child))
        self.assertFalse(effects_allowed(sub_child))
        self.assertEqual(surface_spec(sub_child, "card").borderWidth, 2)
        self.assertFalse(is_high_contrast(sibling))
        self.assertTrue(effects_allowed(sibling))
        self.assertEqual(win.property("fluentMaterial"), "mica")

        # Global high contrast overrides translucent window material
        setMaterialMode(MaterialMode.HIGH_CONTRAST)
        self.assertTrue(is_high_contrast(sibling))
        self.assertFalse(effects_allowed(sibling))
        self.assertEqual(surface_spec(sibling, "input").borderWidth, 2)

        win.deleteLater()

    def test_03_cache_hits_copy_isolation_and_qss_adapter(self):
        win = QWidget()
        win.setProperty("fluentMaterial", "mica")
        child = QWidget(win)
        clear_surface_cache()
        before_stats = surface_cache_stats()

        c1 = surface_color(child, "card", "normal")
        stats1 = surface_cache_stats()
        self.assertEqual(stats1["misses"], before_stats["misses"] + 1)
        c1.setAlpha(12)  # mutate returned copy

        c2 = surface_color(child, "card", "normal")
        stats2 = surface_cache_stats()
        self.assertGreaterEqual(stats2["hits"], stats1["hits"] + 1)
        self.assertNotEqual(c2.alpha(), 12)  # cache not corrupted

        # Material QSS builders & ThemeQssAdapter respond to fluentMaterial changes
        qss_roles = build_material_surface_qss(child, scope="#root")
        self.assertIn('fluentSurfaceRole="card"', qss_roles)
        self.assertIn('fluentCardPage="true"', qss_roles)

        qss_ctrl = build_control_material_qss(child, scope="#root")
        self.assertIn("PushButton", qss_ctrl)
        self.assertIn("LineEdit", qss_ctrl)

        adapter = ThemeQssAdapter(child, builder=lambda w: build_material_surface_qss(w))
        initial_count = adapter.refreshCount
        win.setProperty("fluentMaterial", "high_contrast")
        _flush()
        self.assertGreater(adapter.refreshCount, initial_count)
        self.assertIn("2px solid", child.styleSheet())

        before_detach = adapter.refreshCount
        adapter.detach()
        win.setProperty("fluentMaterial", "solid")
        _flush()
        self.assertEqual(adapter.refreshCount, before_detach)

        win.deleteLater()

    def test_04_p0_stacked_widget_continuous_vs_card_page_and_user_qss(self):
        win = QWidget()
        win.resize(320, 220)
        win.setAutoFillBackground(True)
        pal = win.palette()
        pal.setColor(win.backgroundRole(), QColor("#102030"))
        win.setPalette(pal)
        win.setProperty("fluentMaterial", "solid")

        stack = StackedWidget(win)
        stack.setGeometry(10, 10, 300, 200)
        page_content = QWidget()
        page_card = QWidget()
        page_card.setProperty("fluentCardPage", True)
        stack.addWidget(page_content)
        stack.addWidget(page_card)
        stack.setAnimationEnabled(False)
        stack.setCurrentWidget(page_content, popOut=False)
        win.show()
        _flush()

        # Continuous page paints opaque content surface in solid mode
        img_content = _render_widget(win)
        center_px = img_content.pixelColor(160, 110)
        self.assertEqual(center_px.name().lower(), surface_color(stack, "content").name().lower())

        # Card page removes intermediate page fill so parent backdrop (#102030) shows through
        stack.setCurrentWidget(page_card, popOut=False)
        self.assertTrue(stack.isCardPage())
        img_card_page = _render_widget(win)
        self.assertEqual(img_card_page.pixelColor(160, 110).name().lower(), "#102030")

        # isTransparent compatibility still works on content page
        stack.setCurrentWidget(page_content, popOut=False)
        stack.setTransparent(True)
        img_trans = _render_widget(win)
        self.assertEqual(img_trans.pixelColor(160, 110).name().lower(), "#102030")

        # User custom QSS is respected
        stack.setTransparent(False)
        stack.setStyleSheet("StackedWidget { background-color: #123456; border: none; }")
        img_custom = _render_widget(win)
        self.assertEqual(img_custom.pixelColor(160, 110).name().lower(), "#123456")

        win.close()
        win.deleteLater()

    def test_05_p0_scroll_area_and_navigation_panel_overlay_fallback(self):
        win = QWidget()
        win.resize(600, 420)
        win.setProperty("fluentMaterial", "solid")

        # ScrollArea variants preserve transparent viewport and child QSS
        for cls in (ScrollArea, SingleDirectionScrollArea, SmoothScrollArea):
            sc = cls(win)
            sc.enableTransparentBackground()
            content = QWidget()
            btn = PushButton("Child", content)
            btn.setStyleSheet("PushButton { color: #aa1122; }")
            sc.setWidget(content)
            self.assertTrue(sc.isTransparent())
            self.assertFalse(sc.viewport().autoFillBackground())
            self.assertFalse(content.autoFillBackground())
            self.assertIn("#aa1122", btn.styleSheet())

        # NavigationPanel: persistent vs overlay MENU and acrylic gating
        nav = NavigationPanel(win)
        nav.resize(260, 400)
        nav.setAcrylicEnabled(True)
        self.assertFalse(nav.scrollArea.viewport().autoFillBackground())

        # In solid mode, effects_allowed is False => _canDrawAcrylic MUST be False
        self.assertFalse(nav._canDrawAcrylic())

        # In high contrast, _canDrawAcrylic MUST be False
        win.setProperty("fluentMaterial", "high_contrast")
        self.assertFalse(nav._canDrawAcrylic())

        # In window acrylic mode, avoid nested blur => _canDrawAcrylic MUST be False
        win.setProperty("fluentMaterial", "acrylic")
        self.assertFalse(nav._canDrawAcrylic())

        # Overlay MENU renders crisp opaque fallback in solid & high contrast
        nav.displayMode = NavigationDisplayMode.MENU
        win.setProperty("fluentMaterial", "solid")
        img_solid_menu = _render_widget(nav, QColor(0, 0, 0, 0))
        self.assertEqual(img_solid_menu.pixelColor(80, 120).alpha(), 255)

        win.setProperty("fluentMaterial", "high_contrast")
        img_hc_menu = _render_widget(nav, QColor(0, 0, 0, 0))
        self.assertEqual(img_hc_menu.pixelColor(80, 120).alpha(), 255)

        # NavigationBar & TopNavigationBar viewports stay transparent
        bar = NavigationBar(win)
        self.assertFalse(bar.scrollArea.viewport().autoFillBackground())
        top_bar = TopNavigationBar(win)
        self.assertFalse(top_bar.scrollArea.viewport().autoFillBackground())

        win.deleteLater()

    def test_06_p0_cards_and_setting_cards_live_material_updates(self):
        win = QWidget()
        win.resize(420, 320)
        win.setProperty("fluentMaterial", "solid")

        # Parentless card reparented into window must track material changes
        card = CardWidget()
        card.setParent(win)
        card.resize(240, 80)
        simple = SimpleCardWidget(win)
        simple.resize(240, 80)
        elevated = ElevatedCardWidget(win)
        elevated.resize(240, 80)
        sep = CardSeparator(win)
        sep.resize(200, 3)
        setting = SettingCard(FIF.SETTING, "Setting", "Description", win)
        setting.resize(360, 70)
        expand = ExpandSettingCard(FIF.SETTING, "Expand", "Details", win)
        expand.resize(360, 70)
        self.assertFalse(expand.viewport().autoFillBackground())

        self.assertEqual(card.backgroundColor.alpha(), 255)
        self.assertEqual(simple.backgroundColor.alpha(), 255)

        # Switch to mica -> cards become translucent
        win.setProperty("fluentMaterial", "mica")
        _flush()
        self.assertLess(card.backgroundColor.alpha(), 255)
        self.assertLess(simple.backgroundColor.alpha(), 255)

        # Switch to high_contrast -> opaque + shadow disabled on elevated card
        win.setProperty("fluentMaterial", "high_contrast")
        _flush()
        self.assertEqual(card.backgroundColor.alpha(), 255)
        self.assertEqual(elevated.shadowAni.hoverColor.alpha(), 0)

        for w in (card, simple, elevated, sep, setting, expand):
            img = _render_widget(w)
            self.assertFalse(img.isNull())

        win.deleteLater()

    def test_07_p1_basic_controls_states_focus_error_and_user_qss(self):
        win = QWidget()
        win.resize(520, 520)
        layout = QVBoxLayout(win)

        btn = PushButton("Standard", win)
        pbtn = PrimaryPushButton("Primary", win)
        tbtn = ToggleButton("Toggle", win)
        tbtn.setChecked(True)
        tool_btn = ToolButton(FIF.SETTING, win)
        radio = RadioButton("Option A", win)
        radio.setChecked(True)
        le = LineEdit(win)
        le.setText("Hello")
        sle = SearchLineEdit(win)
        combo = ComboBox(win)
        combo.addItems(["One", "Two"])
        ecombo = EditableComboBox(win)
        ecombo.addItems(["Alpha", "Beta"])
        sw = SwitchButton(win)
        sw.setChecked(True)
        sl = Slider(Qt.Horizontal, win)
        sl.setValue(60)
        chk = CheckBox("Agree", win)
        chk.setChecked(True)
        tabs = TabBar(win)
        tabs.addTab("t1", "General")
        tabs.addTab("t2", "Appearance")
        seg = SegmentedWidget(win)
        seg.addItem("s1", "Day")
        seg.addItem("s2", "Week")
        seg.setCurrentItem("s1")
        bar = InfoBar(
            InfoBarIcon.ERROR, "Error", "Validation failed",
            duration=-1, position=InfoBarPosition.NONE, parent=win,
        )

        controls = [btn, pbtn, tbtn, tool_btn, radio, le, sle, combo, ecombo, sw, sl, chk, tabs, seg, bar]
        for c in controls:
            layout.addWidget(c)

        win.show()
        _flush()

        # Verify rendering across all themes and material modes
        for theme in (Theme.LIGHT, Theme.DARK):
            setTheme(theme, save=False)
            for mat in ("solid", "mica", "acrylic", "high_contrast"):
                win.setProperty("fluentMaterial", mat)
                _flush()
                img = _render_widget(win, surface_color(win, "base"))
                self.assertFalse(img.isNull())

        # LineEdit error state sets fluentError and renders visibly even unfocused
        setTheme(Theme.LIGHT, save=False)
        win.setProperty("fluentMaterial", "solid")
        le.clearFocus()
        _flush()
        img_normal_le = _render_widget(le, QColor("#f3f3f3"))
        le.setError(True)
        self.assertTrue(le.property("fluentError"))
        img_error_le = _render_widget(le, QColor("#f3f3f3"))
        self.assertNotEqual(img_normal_le, img_error_le)

        # Focused button renders visible focus ring (differs from unfocused)
        btn.clearFocus()
        _flush()
        img_btn_unfocused = _render_widget(btn, QColor("#f3f3f3"))
        btn.setFocus()
        _flush()
        if btn.hasFocus():
            img_btn_focused = _render_widget(btn, QColor("#f3f3f3"))
            self.assertNotEqual(img_btn_unfocused, img_btn_focused)

        # User custom QSS is detected and preserved
        custom_btn = PushButton("Custom", win)
        setCustomStyleSheet(custom_btn, "PushButton { color: #ff00aa; }", "PushButton { color: #00ffaa; }")
        self.assertTrue(has_user_custom_qss(custom_btn))
        self.assertIn("#ff00aa", custom_btn.styleSheet())
        win.setProperty("fluentMaterial", "high_contrast")
        _flush()
        self.assertIn("#ff00aa", custom_btn.styleSheet())

        # Single state table precedence: disabled > error > pressed > selected > focus > hover > normal
        self.assertEqual(control_state_spec(le, disabled=True, error=True).state, "disabled")
        self.assertEqual(control_state_spec(le, error=True, focused=True).state, "error")
        self.assertEqual(control_state_spec(le, pressed=True, hovered=True).state, "pressed")
        self.assertEqual(control_state_spec(le, selected=True, hovered=True).state, "selected")
        self.assertEqual(control_state_spec(le, focused=True, hovered=True).state, "focus")
        self.assertEqual(control_state_spec(le, hovered=True).state, "hover")
        self.assertEqual(control_state_spec(le).state, "normal")

        win.close()
        win.deleteLater()

    def test_08_repeated_create_destroy_no_dangling_callbacks(self):
        win = QWidget()
        win.setProperty("fluentMaterial", "solid")
        for _ in range(25):
            card = CardWidget(win)
            btn = PushButton("Tmp", win)
            le = LineEdit(win)
            card.deleteLater()
            btn.deleteLater()
            le.deleteLater()
            _flush()

        # Toggling material & theme after teardown must never raise RuntimeError
        win.setProperty("fluentMaterial", "mica")
        win.setProperty("fluentMaterial", "high_contrast")
        setTheme(Theme.DARK, save=False)
        setTheme(Theme.LIGHT, save=False)
        _flush()
        win.deleteLater()

    def test_09_weakref_gc_for_builtin_bound_methods_and_dedup(self):
        import gc
        import weakref
        from qfluentwidgets.common.material_surface import (
            _window_hubs,
            _wrap_callback,
            subscribe_material_surface,
            unsubscribe_material_surface,
        )

        host = QWidget()
        host.setProperty("fluentMaterial", "mica")

        # Builtin bound method wrapper deduplicates and holds no strong ref
        sample = PushButton("Dedup", host)
        w1 = _wrap_callback(sample.update)
        w2 = _wrap_callback(sample.update)
        self.assertEqual(w1, w2)
        subscribe_material_surface(sample, sample.update)
        hub = _window_hubs.get(host)
        self.assertIsNotNone(hub)
        self.assertEqual(len(hub._subscribers[sample]), 1)
        unsubscribe_material_surface(sample, sample.update)
        self.assertNotIn(sample, hub._subscribers)
        sample.deleteLater()
        _flush()

        # 50 PushButtons deleted via deleteLater must all be GC-collected with 0 hub entries left
        refs = []
        for i in range(50):
            b = PushButton(f"B{i}", host)
            refs.append(weakref.ref(b))
            b.deleteLater()
        del b
        _flush()
        gc.collect()
        alive = sum(1 for r in refs if r() is not None)
        self.assertEqual(alive, 0, f"Expected 0 alive PushButtons after deleteLater+gc, got {alive}")
        self.assertEqual(len(hub._subscribers), 0, f"Expected 0 hub subscribers left, got {len(hub._subscribers)}")

        host.deleteLater()
        _flush()

    def test_10_reparent_parentless_widget_migrates_hub(self):
        from qfluentwidgets.common.material_surface import _window_hubs, subscribe_material_surface

        # Direct: PushButton() -> host layout
        host = QWidget()
        layout = QVBoxLayout(host)
        host.setProperty("fluentMaterial", "solid")

        btn = PushButton("Orphan")
        hits = []
        subscribe_material_surface(btn, lambda: hits.append(effective_material(btn)))
        self.assertIn(btn, _window_hubs)

        layout.addWidget(btn)
        _flush()
        self.assertNotIn(btn, _window_hubs)
        self.assertIn(host, _window_hubs)
        host_hub = _window_hubs[host]
        self.assertIn(btn, host_hub._subscribers)

        hits.clear()
        host.setProperty("fluentMaterial", "mica")
        _flush()
        self.assertIn("mica", hits)

        # Nested: PushButton() -> page -> host layout
        page = QWidget()
        page_layout = QVBoxLayout(page)
        nested_btn = PushButton("Nested")
        nested_hits = []
        subscribe_material_surface(nested_btn, lambda: nested_hits.append(effective_material(nested_btn)))
        page_layout.addWidget(nested_btn)
        _flush()
        self.assertNotIn(nested_btn, _window_hubs)
        self.assertIn(page, _window_hubs)

        layout.addWidget(page)
        _flush()
        self.assertNotIn(page, _window_hubs)
        self.assertIn(nested_btn, host_hub._subscribers)

        nested_hits.clear()
        host.setProperty("fluentMaterial", "acrylic")
        _flush()
        self.assertIn("acrylic", nested_hits)

        host.deleteLater()
        _flush()

    def test_11_theme_changed_finished_redispatches_after_qss_polish(self):
        from qfluentwidgets.common.config import qconfig
        from qfluentwidgets.common.material_surface import subscribe_material_surface

        host = QWidget()
        host.setProperty("fluentMaterial", "mica")
        events = []

        child = QWidget(host)
        # Record both resolved data surface and whether themeChangedFinished fired
        subscribe_material_surface(
            child,
            lambda: events.append(
                (surface_color(child, SurfaceRole.DATA).getRgb(), is_high_contrast(child))
            ),
        )

        # Light -> Dark: hub must re-dispatch after themeChangedFinished (post-QSS polish)
        events.clear()
        setTheme(Theme.DARK, save=False)
        _flush()
        expected_dark_data = (36, 36, 36, 224)
        self.assertGreaterEqual(len(events), 2, f"Expected pre + post themeChangedFinished dispatch, got {events}")
        self.assertEqual(events[-1][0], expected_dark_data)

        # Simulate QSS polish clobbering state, then emit themeChangedFinished explicitly
        events.clear()
        qconfig.themeChangedFinished.emit()
        _flush()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[-1][0], expected_dark_data)

        host.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
