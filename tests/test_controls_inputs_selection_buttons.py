# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QButtonGroup, QWidget

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.widgets.inputs_buttons import (
    FilledPushButton,
    FilledToolButton,
    GlassPushButton,
    HyperlinkToolButton,
    LuminaPushButton,
    OutlinedPushButton,
    OutlinedToolButton,
    RoundPushButton,
    RoundToolButton,
    TextPushButton,
    TextToolButton,
    TransparentCircleToolButton,
)
from qfluentwidgets.components.widgets.inputs_selection import (
    Chip,
    RangeSlider,
    SubtitleCheckBox,
    SubtitleRadioButton,
)


class _ButtonAndSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        setTheme(Theme.LIGHT)

    def _render_states(self, widget: QWidget):
        widget.show()
        self.app.processEvents()
        self.assertFalse(widget.grab().isNull())

        widget.setEnabled(False)
        widget.repaint()
        self.assertFalse(widget.grab().isNull())

        widget.setEnabled(True)
        setTheme(Theme.DARK)
        widget.repaint()
        self.assertFalse(widget.grab().isNull())
        setTheme(Theme.LIGHT)
        widget.hide()

    def test_all_button_variants_render_and_states(self):
        push_classes = [
            FilledPushButton,
            OutlinedPushButton,
            TextPushButton,
            RoundPushButton,
            GlassPushButton,
            LuminaPushButton,
        ]
        tool_classes = [
            FilledToolButton,
            OutlinedToolButton,
            TextToolButton,
            RoundToolButton,
            TransparentCircleToolButton,
        ]

        pixmaps = {}
        for cls in push_classes:
            btn = cls("Action")
            btn.setIcon(FIF.ADD)
            btn.resize(130, 38)
            btn.show()
            self.app.processEvents()
            img = btn.grab().toImage()
            self.assertFalse(img.isNull())
            pixmaps[cls.__name__] = img.bits().tobytes()
            self._render_states(btn)
            btn.deleteLater()

        # Verify visual distinctness across push button variants
        unique_renders = set(pixmaps.values())
        self.assertGreaterEqual(len(unique_renders), len(push_classes) - 1)

        for cls in tool_classes:
            btn = cls(FIF.SETTING)
            btn.resize(40, 40)
            self._render_states(btn)
            btn.deleteLater()

    def test_button_variant_specific_apis(self):
        filled = FilledPushButton("Save")
        filled.setVariant("success")
        self.assertEqual(filled.variant(), "success")
        filled.setBorderRadius(10)
        self.assertEqual(filled.borderRadius(), 10.0)
        filled.setFillColor("#107c10", "#54b054")
        self._render_states(filled)

        filled_tb = FilledToolButton(FIF.ACCEPT)
        filled_tb.setVariant("warning")
        self.assertEqual(filled_tb.variant(), "warning")
        filled_tb.setBorderRadius(8)
        self.assertEqual(filled_tb.borderRadius(), 8.0)

        outlined = OutlinedPushButton("Filter")
        outlined.setCheckable(True)
        outlined.setChecked(True)
        outlined.setVariant("error")
        outlined.setOutlineColor("#c42b1c", "#ff99a4")
        self.assertTrue(outlined.isChecked())
        self._render_states(outlined)

        outlined_tb = OutlinedToolButton(FIF.FILTER)
        outlined_tb.setCheckable(True)
        outlined_tb.setChecked(True)
        outlined_tb.setVariant("info")
        self._render_states(outlined_tb)

        text_btn = TextPushButton("More")
        text_btn.setVariant("danger")
        self.assertEqual(text_btn.variant(), "danger")
        text_tb = TextToolButton(FIF.INFO)
        text_tb.setVariant("info")
        self.assertEqual(text_tb.variant(), "info")

        round_btn = RoundPushButton("Pill")
        round_btn.resize(110, 36)
        self.assertAlmostEqual(round_btn.borderRadius(), 18.0)
        round_btn.setAccent(True)
        self.assertTrue(round_btn.isAccent())
        round_btn.setBorderRadius(8)
        self.assertEqual(round_btn.borderRadius(), 8.0)

        round_tb = RoundToolButton(FIF.PLAY)
        round_tb.resize(40, 40)
        self.assertAlmostEqual(round_tb.borderRadius(), 20.0)
        round_tb.setAccent(True)
        self.assertTrue(round_tb.isAccent())

        glass = GlassPushButton("Glass")
        glass.setTintColor(QColor(0, 120, 212))
        glass.setBorderRadius(12)
        self._render_states(glass)

        lumina = LuminaPushButton("Lumina")
        lumina.setGlowColors("#0078d4", "#00b7c3")
        lumina.setBorderRadius(10)
        self._render_states(lumina)

        circle_tb = TransparentCircleToolButton(FIF.CLOSE)
        circle_tb.setCheckable(True)
        circle_tb.setChecked(True)
        self._render_states(circle_tb)

        link_tb = HyperlinkToolButton("https://example.com", FIF.LINK)
        self.assertEqual(link_tb.url, QUrl("https://example.com"))
        link_tb.setUrl("https://qt.io")
        self.assertEqual(link_tb.getUrl().toString(), "https://qt.io")
        self._render_states(link_tb)

    def test_chip_behavior_signals_and_keyboard(self):
        chip = Chip("Python", icon=FIF.TAG, closable=True, checkable=True)
        toggled_events = []
        clicked_events = []
        closed_events = []
        chip.toggled.connect(toggled_events.append)
        chip.clicked.connect(lambda: clicked_events.append(True))
        chip.closed.connect(lambda: closed_events.append(True))

        self.assertFalse(chip.isChecked())
        self.assertTrue(chip.isClosable())
        self.assertTrue(chip.isCheckable())

        # Space toggles and clicks
        chip.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier))
        self.assertTrue(chip.isChecked())
        self.assertEqual(toggled_events, [True])
        self.assertEqual(len(clicked_events), 1)

        # Delete emits closed
        chip.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(len(closed_events), 1)

        # Close button click emits closed
        chip.closeButton.click()
        self.assertEqual(len(closed_events), 2)

        # Non-checkable chip ignores setChecked
        chip.setCheckable(False)
        self.assertFalse(chip.isChecked())
        chip.setChecked(True)
        self.assertFalse(chip.isChecked())

        chip.setCheckedColor("#107c10", "#54b054")
        chip.setBorderRadius(6)
        self.assertEqual(chip.borderRadius(), 6.0)
        self._render_states(chip)

    def test_subtitle_checkbox_and_radio_button(self):
        cb = SubtitleCheckBox("Enable sync", "Sync settings across devices")
        cb.setTristate(True)
        self.assertEqual(cb.text(), "Enable sync")
        self.assertEqual(cb.subtitle(), "Sync settings across devices")
        cb.setCheckState(Qt.CheckState.PartiallyChecked)
        self.assertEqual(cb.checkState(), Qt.CheckState.PartiallyChecked)
        cb.setCheckState(Qt.CheckState.Checked)
        self.assertTrue(cb.isChecked())
        cb.setSubtitle("Updated description")
        self.assertEqual(cb.subtitle(), "Updated description")
        self._render_states(cb)

        container = QWidget()
        group = QButtonGroup(container)
        rb1 = SubtitleRadioButton("Light", "Bright appearance", container)
        rb2 = SubtitleRadioButton("Dark", "Reduced glare at night", container)
        group.addButton(rb1)
        group.addButton(rb2)
        rb1.setChecked(True)
        self.assertTrue(rb1.isChecked())
        rb2.setChecked(True)
        self.assertFalse(rb1.isChecked())
        self.assertTrue(rb2.isChecked())
        self._render_states(rb1)
        self._render_states(rb2)
        container.deleteLater()

    def test_range_slider_non_crossing_keyboard_and_vertical(self):
        slider = RangeSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValues(25, 75)
        slider.resize(260, 30)

        events = []
        low_events = []
        high_events = []
        slider.valueChanged.connect(lambda lo, hi: events.append((lo, hi)))
        slider.lowValueChanged.connect(low_events.append)
        slider.highValueChanged.connect(high_events.append)

        # Low handle cannot cross high handle
        slider.setLowValue(90)
        self.assertEqual(slider.values(), (75, 75))
        # High handle cannot cross low handle
        slider.setHighValue(10)
        self.assertEqual(slider.values(), (75, 75))

        # Swapped pair in setValues is normalized
        slider.setValues(80, 20)
        self.assertEqual(slider.values(), (20, 80))

        # Minimum span enforcement
        slider.setMinimumSpan(15)
        slider.setLowValue(75)
        self.assertEqual(slider.values(), (65, 80))
        slider.setHighValue(70)
        self.assertEqual(slider.values(), (65, 80))

        # Keyboard controls for low handle
        slider.setSingleStep(5)
        slider.setPageStep(10)
        slider.setActiveHandle(0)
        slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(slider.lowValue(), 60)
        slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Home, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(slider.lowValue(), 0)

        # Switch to high handle and use PageUp / End
        slider.setActiveHandle(1)
        slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_PageUp, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(slider.highValue(), 90)
        slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_End, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(slider.highValue(), 100)

        # Focus next child toggles between handles inside slider
        slider.show()
        slider.setFocus()
        self.app.processEvents()
        slider.setActiveHandle(0)
        self.assertFalse(slider.focusNextPrevChild(True))
        self.assertEqual(slider.activeHandle(), 1)
        self.assertFalse(slider.focusNextPrevChild(False))
        self.assertEqual(slider.activeHandle(), 0)

        # Mouse press / drag updates nearest handle
        pos = QPointF(slider._valueToPos(30), slider.height() / 2.0)
        press = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress,
            pos,
            pos,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        slider.mousePressEvent(press)
        self.assertEqual(slider.lowValue(), 30)
        release = QMouseEvent(
            QMouseEvent.Type.MouseButtonRelease,
            pos,
            pos,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        slider.mouseReleaseEvent(release)

        self.assertTrue(len(events) > 0)
        self.assertTrue(len(low_events) > 0)
        self.assertTrue(len(high_events) > 0)

        # Vertical orientation rendering & bounds
        vslider = RangeSlider(Qt.Orientation.Vertical)
        vslider.setRange(0, 50)
        vslider.setValues(10, 40)
        vslider.resize(30, 200)
        self._render_states(vslider)
        self._render_states(slider)


if __name__ == "__main__":
    unittest.main()
