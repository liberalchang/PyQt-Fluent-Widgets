# coding:utf-8
import gc
import os
import unittest
import weakref

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QLocale, QPoint, QPointF, Qt
from PySide6.QtGui import QAccessible, QColor, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QSlider, QVBoxLayout, QWidget

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    SemanticColor,
    resetDesignTokens,
    semanticColor,
    setDensity,
    setMaterialMode,
)
from qfluentwidgets.common.material_surface import (
    clear_surface_cache,
    set_surface_material_override,
)
from qfluentwidgets.common.style_sheet import setTheme, themeColor
from qfluentwidgets.common.theme_a11y import (
    audit_widget_accessibility,
    composite_color,
    contrast_ratio,
)
from qfluentwidgets.components.widgets.inputs_editors import (
    CodeEdit,
    PinBox,
    TokenLineEdit,
)
from qfluentwidgets.components.widgets.inputs_selection import Chip, RangeSlider
from qfluentwidgets.components.widgets.inputs_shortcuts import ShortcutPicker


def _image_bytes(widget: QWidget) -> bytes:
    img = widget.grab().toImage()
    return bytes(img.constBits())


def _child_slider_ifaces(slider: RangeSlider):
    parent_iface = QAccessible.queryAccessibleInterface(slider)
    assert parent_iface is not None
    result = []
    for i in range(parent_iface.childCount()):
        child = parent_iface.child(i)
        if child is not None and child.role() == QAccessible.Role.Slider:
            result.append(child)
    return result


class TestM20InputsAccessibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls._origLocale = QLocale()

    def setUp(self):
        resetDesignTokens()
        setMaterialMode(MaterialMode.SOLID)
        setDensity(DensityMode.STANDARD)
        setTheme(Theme.LIGHT)
        QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        clear_surface_cache()

    def tearDown(self):
        resetDesignTokens()
        setMaterialMode(MaterialMode.SOLID)
        setDensity(DensityMode.STANDARD)
        setTheme(Theme.LIGHT)
        QLocale.setDefault(self._origLocale)
        clear_surface_cache()

    # ------------------------------------------------------------------
    # RangeSlider: QAccessible dual endpoints, bounds, disabled, keyboard,
    # focus/tab order, zh_CN/en_US names, lifecycle
    # ------------------------------------------------------------------
    def test_range_slider_accessible_dual_value_interfaces(self):
        slider = RangeSlider(Qt.Orientation.Horizontal)
        slider.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        slider.setRange(0, 100)
        slider.setMinimumSpan(10)
        slider.setSingleStep(5)
        slider.setPageStep(20)
        slider.setValues(20, 80)
        slider.resize(260, 32)
        slider.show()
        self.app.processEvents()

        low_events = []
        high_events = []
        pair_events = []
        slider.lowValueChanged.connect(low_events.append)
        slider.highValueChanged.connect(high_events.append)
        slider.valueChanged.connect(lambda lo, hi: pair_events.append((lo, hi)))

        try:
            ifaces = _child_slider_ifaces(slider)
            self.assertEqual(len(ifaces), 2)

            low_iface, high_iface = ifaces
            vi_low = low_iface.valueInterface()
            vi_high = high_iface.valueInterface()
            self.assertIsNotNone(vi_low)
            self.assertIsNotNone(vi_high)

            # Verify independent readable values & constrained bounds
            self.assertEqual(vi_low.currentValue(), 20)
            self.assertEqual(vi_low.minimumValue(), 0)
            self.assertEqual(vi_low.maximumValue(), 70)
            self.assertEqual(vi_low.minimumStepSize(), 5)

            self.assertEqual(vi_high.currentValue(), 80)
            self.assertEqual(vi_high.minimumValue(), 30)
            self.assertEqual(vi_high.maximumValue(), 100)
            self.assertEqual(vi_high.minimumStepSize(), 5)

            # Independently set low endpoint via QAccessibleValueInterface
            vi_low.setCurrentValue(35)
            self.app.processEvents()
            self.assertEqual(slider.values(), (35, 80))
            self.assertEqual(vi_low.currentValue(), 35)
            self.assertEqual(vi_high.currentValue(), 80)
            self.assertEqual(vi_high.minimumValue(), 45)
            self.assertEqual(low_events[-1], 35)
            self.assertEqual(pair_events[-1], (35, 80))

            # Attempt to cross high endpoint -> clamped to high - minimumSpan (70)
            vi_low.setCurrentValue(95)
            self.app.processEvents()
            self.assertEqual(slider.values(), (70, 80))
            self.assertEqual(vi_low.currentValue(), 70)
            self.assertEqual(vi_high.minimumValue(), 80)

            # Attempt to cross low endpoint from high -> clamped to low + minimumSpan (80)
            vi_high.setCurrentValue(10)
            self.app.processEvents()
            self.assertEqual(slider.values(), (70, 80))
            self.assertEqual(vi_high.currentValue(), 80)

            # Independently raise high endpoint
            vi_high.setCurrentValue(90)
            self.app.processEvents()
            self.assertEqual(slider.values(), (70, 90))
            self.assertEqual(vi_low.maximumValue(), 80)
            self.assertEqual(high_events[-1], 90)

            # Programmatic setValues updates both QAccessible interfaces safely (including large jump)
            slider.setValues(5, 15)
            self.app.processEvents()
            self.assertEqual(vi_low.currentValue(), 5)
            self.assertEqual(vi_high.currentValue(), 15)
            self.assertEqual(vi_low.maximumValue(), 5)
            self.assertEqual(vi_high.minimumValue(), 15)

            # Degenerate zero-width range stays valid
            slider.setRange(50, 50)
            self.app.processEvents()
            self.assertEqual(slider.values(), (50, 50))
            self.assertEqual(vi_low.minimumValue(), 50)
            self.assertEqual(vi_low.maximumValue(), 50)
            self.assertEqual(vi_high.minimumValue(), 50)
            self.assertEqual(vi_high.maximumValue(), 50)

            # Inverted range normalizes cleanly
            slider.setRange(80, 20)
            slider.setMinimumSpan(0)
            slider.setValues(30, 60)
            self.app.processEvents()
            self.assertEqual((slider.minimum(), slider.maximum()), (20, 80))
            self.assertEqual((vi_low.minimumValue(), vi_low.maximumValue()), (20, 60))
            self.assertEqual((vi_high.minimumValue(), vi_high.maximumValue()), (30, 80))
        finally:
            slider.close()
            slider.deleteLater()
            self.app.processEvents()

    def test_range_slider_disabled_blocks_accessible_and_keyboard_mutation(self):
        slider = RangeSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValues(25, 75)
        slider.resize(240, 32)
        slider.show()
        self.app.processEvents()

        events = []
        slider.valueChanged.connect(lambda lo, hi: events.append((lo, hi)))
        slider.setEnabled(False)
        self.app.processEvents()

        try:
            low_iface, high_iface = _child_slider_ifaces(slider)
            self.assertTrue(low_iface.state().disabled)
            self.assertTrue(high_iface.state().disabled)

            low_iface.valueInterface().setCurrentValue(50)
            high_iface.valueInterface().setCurrentValue(90)
            self.app.processEvents()

            child_sliders = slider.findChildren(QSlider)
            for s in child_sliders:
                QTest.keyClick(s, Qt.Key.Key_Right)
                QTest.keyClick(s, Qt.Key.Key_PageUp)
            self.app.processEvents()

            self.assertEqual(slider.values(), (25, 75))
            self.assertEqual(low_iface.valueInterface().currentValue(), 25)
            self.assertEqual(high_iface.valueInterface().currentValue(), 75)
            self.assertEqual(events, [])
        finally:
            slider.close()
            slider.deleteLater()
            self.app.processEvents()

    def test_range_slider_locales_zh_cn_and_en_us(self):
        slider = RangeSlider(Qt.Orientation.Horizontal)
        slider.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        slider.show()
        self.app.processEvents()

        try:
            low_iface, high_iface = _child_slider_ifaces(slider)
            self.assertEqual(slider.accessibleName(), "Range slider")
            self.assertEqual(low_iface.text(QAccessible.Text.Name), "Minimum value")
            self.assertEqual(high_iface.text(QAccessible.Text.Name), "Maximum value")

            slider.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            self.assertEqual(slider.accessibleName(), "范围滑块")
            self.assertEqual(low_iface.text(QAccessible.Text.Name), "最小值")
            self.assertEqual(high_iface.text(QAccessible.Text.Name), "最大值")

            slider.setAccessibleName("价格范围")
            self.app.processEvents()
            self.assertEqual(slider.accessibleName(), "价格范围")
            self.assertEqual(low_iface.text(QAccessible.Text.Name), "价格范围 最小值")
            self.assertEqual(high_iface.text(QAccessible.Text.Name), "价格范围 最大值")

            slider.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
            slider.setAccessibleName("Price")
            self.app.processEvents()
            self.assertEqual(low_iface.text(QAccessible.Text.Name), "Price Minimum value")
            self.assertEqual(high_iface.text(QAccessible.Text.Name), "Price Maximum value")
        finally:
            slider.close()
            slider.deleteLater()
            self.app.processEvents()

    def test_range_slider_keyboard_tab_order_focus_ring_and_lifecycle(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        prev_btn = QPushButton("Before", host)
        slider = RangeSlider(Qt.Orientation.Horizontal, host)
        slider.setRange(0, 100)
        slider.setSingleStep(5)
        slider.setPageStep(15)
        slider.setMinimumSpan(10)
        slider.setValues(20, 80)
        next_btn = QPushButton("After", host)
        layout.addWidget(prev_btn)
        layout.addWidget(slider)
        layout.addWidget(next_btn)
        host.resize(300, 160)
        host.show()
        host.activateWindow()
        self.app.processEvents()

        low_s, high_s = slider._lowSlider, slider._highSlider
        unfocused_img = _image_bytes(slider)

        # Tab chain: prev_btn -> low_s -> high_s -> next_btn (exactly 2 stops in RangeSlider)
        prev_btn.setFocus()
        self.app.processEvents()
        QTest.keyClick(prev_btn, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(low_s.hasFocus())
        self.assertEqual(slider.activeHandle(), 0)
        focused_low_img = _image_bytes(slider)
        self.assertNotEqual(unfocused_img, focused_low_img)

        # Keyboard adjustment on low handle child QSlider
        QTest.keyClick(low_s, Qt.Key.Key_Right)
        QTest.keyClick(low_s, Qt.Key.Key_PageUp)
        self.app.processEvents()
        self.assertEqual(slider.lowValue(), 40)

        # Tab to high handle
        QTest.keyClick(low_s, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(high_s.hasFocus())
        self.assertEqual(slider.activeHandle(), 1)
        focused_high_img = _image_bytes(slider)
        self.assertNotEqual(focused_low_img, focused_high_img)

        # Keyboard adjustment on high handle child QSlider
        QTest.keyClick(high_s, Qt.Key.Key_Left)
        QTest.keyClick(high_s, Qt.Key.Key_End)
        self.app.processEvents()
        self.assertEqual(slider.highValue(), 100)

        # Tab out to next_btn
        QTest.keyClick(high_s, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(next_btn.hasFocus())

        # Shift+Tab reverses cleanly without focus trap
        QTest.keyClick(next_btn, Qt.Key.Key_Backtab)
        self.app.processEvents()
        self.assertTrue(high_s.hasFocus())
        QTest.keyClick(high_s, Qt.Key.Key_Backtab)
        self.app.processEvents()
        self.assertTrue(low_s.hasFocus())
        QTest.keyClick(low_s, Qt.Key.Key_Backtab)
        self.app.processEvents()
        self.assertTrue(prev_btn.hasFocus())

        # Mouse click on groove updates value and focuses active handle
        pos = QPointF(slider._valueToPos(25), slider.height() / 2.0)
        slider.mousePressEvent(
            QMouseEvent(
                QMouseEvent.Type.MouseButtonPress,
                pos,
                pos,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )
        slider.mouseReleaseEvent(
            QMouseEvent(
                QMouseEvent.Type.MouseButtonRelease,
                pos,
                pos,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )
        self.app.processEvents()
        self.assertEqual(slider.lowValue(), 25)
        self.assertTrue(low_s.hasFocus())

        # Verify child QSliders remain visually inside RangeSlider and paint zero native chrome
        self.assertTrue(slider.rect().contains(low_s.geometry()))
        self.assertTrue(slider.rect().contains(high_s.geometry()))
        slider.clearFocus()
        low_s.clearFocus()
        high_s.clearFocus()
        self.app.processEvents()
        with_children = _image_bytes(slider)
        low_s.hide()
        high_s.hide()
        self.app.processEvents()
        without_children = _image_bytes(slider)
        self.assertEqual(with_children, without_children)

        # Safe Qt lifecycle: deleteLater + DeferredDelete + gc + global token dispatch
        wref = weakref.ref(slider)
        host.close()
        host.deleteLater()
        del prev_btn, slider, next_btn, low_s, high_s, layout, host
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        gc.collect()
        self.assertIsNone(wref())
        setDensity(DensityMode.COMPACT)
        setTheme(Theme.DARK)
        self.app.processEvents()

    def test_range_slider_vertical_accessible_and_keyboard(self):
        vslider = RangeSlider(Qt.Orientation.Vertical)
        vslider.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        vslider.setRange(0, 50)
        vslider.setSingleStep(5)
        vslider.setValues(10, 40)
        vslider.resize(32, 200)
        vslider.show()
        self.app.processEvents()

        try:
            low_iface, high_iface = _child_slider_ifaces(vslider)
            self.assertEqual(low_iface.valueInterface().currentValue(), 10)
            self.assertEqual(high_iface.valueInterface().currentValue(), 40)

            QTest.keyClick(vslider._lowSlider, Qt.Key.Key_Up)
            QTest.keyClick(vslider._highSlider, Qt.Key.Key_Down)
            self.app.processEvents()
            self.assertEqual(vslider.values(), (15, 35))
            self.assertEqual(low_iface.valueInterface().currentValue(), 15)
            self.assertEqual(high_iface.valueInterface().currentValue(), 35)
        finally:
            vslider.close()
            vslider.deleteLater()
            self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()

    # ------------------------------------------------------------------
    # Chip: contrast, checked focus ring, density, bilingual close name
    # ------------------------------------------------------------------
    def test_chip_contrast_focus_ring_density_and_locale(self):
        chip = Chip("Python", closable=True, checkable=True, checked=True)
        chip.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        chip.show()
        self.app.processEvents()

        try:
            self.assertEqual(chip.height(), 28)
            self.assertEqual(chip.closeButton.accessibleName(), "Remove Python")
            chip.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            self.assertEqual(chip.closeButton.accessibleName(), "移除 Python")

            # Checked foreground contrast >= 4.5:1 in light/dark x normal/HC
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                for th in (Theme.LIGHT, Theme.DARK):
                    setTheme(th)
                    self.app.processEvents()
                    bg = chip._backgroundColor()
                    fg = chip._foregroundColor()
                    self.assertGreaterEqual(
                        contrast_ratio(fg, bg),
                        4.5,
                        f"Chip checked contrast failed for {mat.name} {th.name}",
                    )

                    # Focus ring visibly alters pixels even on checked accent background
                    chip.clearFocus()
                    self.app.processEvents()
                    unfocused = _image_bytes(chip)
                    chip.setFocus()
                    self.app.processEvents()
                    focused = _image_bytes(chip)
                    self.assertNotEqual(
                        unfocused,
                        focused,
                        f"Chip checked focus ring invisible for {mat.name} {th.name}",
                    )

            # Density heights
            heights = {}
            for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(d)
                self.app.processEvents()
                heights[d] = chip.height()
            self.assertLess(heights[DensityMode.COMPACT], heights[DensityMode.STANDARD])
            self.assertLess(heights[DensityMode.STANDARD], heights[DensityMode.COMFORTABLE])
        finally:
            chip.close()
            chip.deleteLater()
            self.app.processEvents()

    # ------------------------------------------------------------------
    # PinBox: position names, density, masked privacy, narrow fit
    # ------------------------------------------------------------------
    def test_pin_box_accessible_names_density_privacy_and_narrow_fit(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        pin = PinBox(length=6, numericOnly=True, masked=True, parent=host)
        pin.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        layout.addWidget(pin)
        host.resize(360, 80)
        host.show()
        self.app.processEvents()

        try:
            # Position-aware accessible names in en_US and zh_CN
            cells = pin.cells()
            self.assertEqual(len(cells), 6)
            for i, c in enumerate(cells):
                self.assertEqual(c.accessibleName(), f"PIN digit {i + 1} of 6")

            pin.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            for i, c in enumerate(cells):
                self.assertEqual(c.accessibleName(), f"验证码第 {i + 1} 位，共 6 位")

            pin.setAccessibleName("安全码")
            self.app.processEvents()
            self.assertEqual(cells[0].accessibleName(), "安全码 第 1 位，共 6 位")

            # Masked PIN privacy: QAccessible never leaks raw digits
            pin.setText("948271")
            self.app.processEvents()
            self.assertEqual(pin.text(), "948271")
            for i, c in enumerate(cells):
                self.assertFalse(c.dragEnabled())
                self.assertEqual(c.toolTip(), "")
                hints = c.inputMethodHints()
                self.assertTrue(bool(hints & Qt.InputMethodHint.ImhHiddenText))
                self.assertTrue(bool(hints & Qt.InputMethodHint.ImhSensitiveData))
                iface = QAccessible.queryAccessibleInterface(c)
                self.assertIsNotNone(iface)
                self.assertTrue(iface.state().passwordEdit)
                val_text = iface.text(QAccessible.Text.Value)
                self.assertNotIn("948271"[i], val_text)

            # Density sizing progression
            widths = {}
            heights = {}
            for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(d)
                self.app.processEvents()
                sh = pin.sizeHint()
                widths[d] = sh.width()
                heights[d] = sh.height()
            self.assertLess(widths[DensityMode.COMPACT], widths[DensityMode.STANDARD])
            self.assertLess(widths[DensityMode.STANDARD], widths[DensityMode.COMFORTABLE])
            self.assertLess(heights[DensityMode.COMPACT], heights[DensityMode.STANDARD])
            self.assertLess(heights[DensityMode.STANDARD], heights[DensityMode.COMFORTABLE])

            # Narrow fit: all 6 cells stay inside 200px container with no clipping
            setDensity(DensityMode.STANDARD)
            host.resize(200, 80)
            self.app.processEvents()
            self.assertLessEqual(pin.width(), 200)
            for c in cells:
                self.assertTrue(pin.rect().contains(c.geometry()), f"Cell clipped: {c.geometry()} vs {pin.rect()}")

            # Visible focus ring in light, dark, and high contrast
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                for th in (Theme.LIGHT, Theme.DARK):
                    setTheme(th)
                    cells[0].clearFocus()
                    self.app.processEvents()
                    unfocused = _image_bytes(cells[0])
                    cells[0].setFocus()
                    self.app.processEvents()
                    focused = _image_bytes(cells[0])
                    self.assertNotEqual(unfocused, focused)
        finally:
            host.close()
            host.deleteLater()
            self.app.processEvents()

    # ------------------------------------------------------------------
    # TokenLineEdit, CodeEdit, ShortcutPicker
    # ------------------------------------------------------------------
    def test_token_line_edit_accessibility_density_narrow_and_focus(self):
        tle = TokenLineEdit()
        tle.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        tle.resize(280, 44)
        tle.show()
        self.app.processEvents()

        try:
            self.assertEqual(tle.accessibleName(), "Token input")
            self.assertEqual(tle.lineEdit.accessibleName(), "Add token")
            tle.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            self.assertEqual(tle.lineEdit.accessibleName(), "添加标签")
            tle.setPlaceholderText("Input tag")
            self.assertEqual(tle.lineEdit.accessibleName(), "Input tag")

            # QTest commit and backspace removal
            tle.lineEdit.setFocus()
            QTest.keyClicks(tle.lineEdit, "alpha")
            QTest.keyClick(tle.lineEdit, Qt.Key.Key_Return)
            self.app.processEvents()
            self.assertEqual(tle.tokens(), ["alpha"])

            # Density heights
            mins = {}
            for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(d)
                self.app.processEvents()
                mins[d] = tle.lineEdit.height()
            self.assertLess(mins[DensityMode.COMPACT], mins[DensityMode.STANDARD])
            self.assertLess(mins[DensityMode.STANDARD], mins[DensityMode.COMFORTABLE])

            # Narrow fit keeps inline edit inside container
            setDensity(DensityMode.STANDARD)
            tle.resize(100, 80)
            self.app.processEvents()
            self.assertLessEqual(tle.lineEdit.geometry().right(), tle.rect().right())

            # Focus ring difference in HC and normal
            tle.resize(260, 44)
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                tle.lineEdit.clearFocus()
                self.app.processEvents()
                u = _image_bytes(tle)
                tle.lineEdit.setFocus()
                self.app.processEvents()
                f = _image_bytes(tle)
                self.assertNotEqual(u, f)
        finally:
            tle.close()
            tle.deleteLater()
            self.app.processEvents()

    def test_code_edit_accessibility_contrast_hc_restore_and_focus(self):
        ed = CodeEdit()
        ed.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        ed.setPlainText("def f():\n    return 1\n")
        ed.resize(320, 140)
        ed.show()
        self.app.processEvents()

        try:
            self.assertEqual(ed.accessibleName(), "Code editor")
            ed.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            self.assertEqual(ed.accessibleName(), "代码编辑器")

            # Line number contrast >= 4.5:1 across light/dark/HC
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                for th in (Theme.LIGHT, Theme.DARK):
                    setTheme(th)
                    self.app.processEvents()
                    bg = semanticColor(SemanticColor.BG_SURFACE, th, ed)
                    fg = semanticColor(SemanticColor.TEXT_SECONDARY, th, ed)
                    self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5)

            # Entering HC applies HC stylesheet and leaving restores normal QSS
            setMaterialMode(MaterialMode.HIGH_CONTRAST)
            self.app.processEvents()
            self.assertTrue(ed._hcStyleActive)
            setMaterialMode(MaterialMode.SOLID)
            self.app.processEvents()
            self.assertFalse(ed._hcStyleActive)

            # Density font size progression
            pts = {}
            for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(d)
                self.app.processEvents()
                pts[d] = ed.font().pointSizeF()
            self.assertLess(pts[DensityMode.COMPACT], pts[DensityMode.STANDARD])
            self.assertLess(pts[DensityMode.STANDARD], pts[DensityMode.COMFORTABLE])

            # Visible focus ring overlay changes rendered pixels
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                ed.clearFocus()
                self.app.processEvents()
                u = _image_bytes(ed)
                ed.setFocus()
                self.app.processEvents()
                f = _image_bytes(ed)
                self.assertNotEqual(u, f)
        finally:
            ed.close()
            ed.deleteLater()
            self.app.processEvents()

    def test_shortcut_picker_accessibility_density_contrast_and_keyboard(self):
        picker = ShortcutPicker()
        picker.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        picker.resize(260, 44)
        picker.show()
        self.app.processEvents()

        try:
            self.assertEqual(picker.accessibleName(), "Shortcut picker")
            self.assertIn("Click to record shortcut", picker.displayWidget.accessibleName())
            self.assertEqual(picker.clearButton.accessibleName(), "Clear shortcut")

            picker.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
            self.app.processEvents()
            self.assertEqual(picker.accessibleName(), "快捷键选择器")
            self.assertIn("点击录制快捷键", picker.displayWidget.accessibleName())
            self.assertEqual(picker.clearButton.accessibleName(), "清除快捷键")

            # Record shortcut via QTest keyboard
            picker.displayWidget.setFocus()
            QTest.keyClick(picker.displayWidget, Qt.Key.Key_Space)
            self.app.processEvents()
            self.assertTrue(picker.isRecording())
            self.assertIn("请按下快捷键", picker.displayWidget.accessibleName())

            QTest.keyClick(picker.displayWidget, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
            self.assertFalse(picker.isRecording())
            self.assertEqual(picker.shortcut(), "Ctrl+K")
            self.assertIn("Ctrl+K", picker.displayWidget.accessibleName())

            # Error text exposed as accessibleDescription
            picker.setErrorText("Conflict")
            self.assertEqual(picker.displayWidget.accessibleDescription(), "Conflict")

            # Density heights
            hs = {}
            for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(d)
                self.app.processEvents()
                hs[d] = picker.displayWidget.height()
            self.assertLess(hs[DensityMode.COMPACT], hs[DensityMode.STANDARD])
            self.assertLess(hs[DensityMode.STANDARD], hs[DensityMode.COMFORTABLE])

            # Focus ring & placeholder contrast across light/dark/HC
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                setMaterialMode(mat)
                for th in (Theme.LIGHT, Theme.DARK):
                    setTheme(th)
                    bg = semanticColor(SemanticColor.BG_SURFACE, th, picker)
                    placeholder_fg = semanticColor(SemanticColor.TEXT_SECONDARY, th, picker)
                    self.assertGreaterEqual(contrast_ratio(placeholder_fg, bg), 4.5)

                    picker.clear()
                    picker.displayWidget.clearFocus()
                    self.app.processEvents()
                    u = _image_bytes(picker.displayWidget)
                    picker.displayWidget.setFocus()
                    self.app.processEvents()
                    f = _image_bytes(picker.displayWidget)
                    self.assertNotEqual(u, f)
        finally:
            picker.close()
            picker.deleteLater()
            self.app.processEvents()

    # ------------------------------------------------------------------
    # Full 6-control matrix render & a11y audit
    # ------------------------------------------------------------------
    def test_six_p1_controls_matrix_and_a11y_audit(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        slider = RangeSlider(Qt.Orientation.Horizontal, root)
        chip = Chip("Filter", closable=True, checkable=True, parent=root)
        pin = PinBox(length=4, parent=root)
        tle = TokenLineEdit(parent=root)
        code = CodeEdit(root)
        sc = ShortcutPicker("Ctrl+Shift+K", root)
        for w in (slider, chip, pin, tle, code, sc):
            layout.addWidget(w)

        root.resize(360, 420)
        root.show()
        self.app.processEvents()

        try:
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                set_surface_material_override(root, mat)
                for th in (Theme.LIGHT, Theme.DARK):
                    setTheme(th)
                    for d in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                        setDensity(d)
                        self.app.processEvents()
                        self.assertFalse(root.grab().isNull())

            issues = audit_widget_accessibility(root)
            warnings = [i for i in issues if i.severity == "warning"]
            self.assertEqual(warnings, [], f"Unexpected a11y warnings: {warnings}")
        finally:
            set_surface_material_override(root, None)
            root.close()
            root.deleteLater()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
