# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from qfluentwidgets.common.config import ColorConfigItem, Theme, qconfig
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.components.widgets.feedback_cards import (
    AccentCardWidget,
    ArticleSkeleton,
    CirclePersonaSkeleton,
    ContentDashboardCardWidget,
    DashboardCardWidget,
    SquarePersonaSkeleton,
)
from qfluentwidgets.components.widgets.feedback_color import (
    ColorPaletteSettingCard,
    ColorPickerSettingCard,
    CustomColorPaletteSettingCard,
    CustomColorPickerSettingCard,
    CustomDropDownColorPalette,
    CustomDropDownColorPicker,
    FlowCircleColorPicker,
    HorizontalCircleColorPicker,
    VerticalCircleColorPicker,
)
from qfluentwidgets.components.widgets.feedback_score import (
    MultiScoreWidget,
    SingleScoreWidget,
    StarWidget,
)


def _ensure_app():
    return QApplication.instance() or QApplication([])


class TestFeedbackScore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def test_star_widget_ratios_and_click(self):
        star = StarWidget(fillRatio=0.5, size=28, interactive=True)
        clicks = []
        star.clicked.connect(lambda: clicks.append(True))
        self.assertAlmostEqual(star.fillRatio(), 0.5)
        star.setFillRatio(1.7)
        self.assertAlmostEqual(star.fillRatio(), 1.0)
        star.setFillRatio(-0.3)
        self.assertAlmostEqual(star.fillRatio(), 0.0)
        star.show()
        self.assertFalse(star.grab().isNull())
        QTest.mouseClick(star, Qt.LeftButton)
        self.assertEqual(clicks, [True])
        star.close()
        star.deleteLater()

    def test_single_score_widget_interaction_and_readonly(self):
        score = SingleScoreWidget(maxScore=5, score=2.5, allowHalf=True, showValueText=True)
        changes = []
        score.scoreChanged.connect(changes.append)
        self.assertEqual(score.score(), 2.5)
        score.show()
        self.app.processEvents()

        # Keyboard increment/decrement
        QTest.keyClick(score, Qt.Key_Right)
        self.assertEqual(score.score(), 3.0)
        QTest.keyClick(score, Qt.Key_Left)
        self.assertEqual(score.score(), 2.5)

        # Mouse click on 4th star area
        w_step = score._starSize + score._spacing
        click_pt = score.starsContainer.mapTo(score, score.starsContainer.rect().topLeft())
        click_pt.setX(click_pt.x() + int(3 * w_step + score._starSize * 0.8))
        click_pt.setY(click_pt.y() + score._starSize // 2)
        QTest.mouseClick(score, Qt.LeftButton, pos=click_pt)
        self.assertEqual(score.score(), 4.0)

        # Read-only ignores clicks and keys
        score.setReadOnly(True)
        QTest.keyClick(score, Qt.Key_Left)
        self.assertEqual(score.score(), 4.0)

        # Disabling half-stars rounds values
        score.setAllowHalf(False)
        score.setScore(3.6)
        self.assertEqual(score.score(), 4.0)
        self.assertFalse(score.grab().isNull())
        self.assertTrue(len(changes) >= 2)
        score.close()
        score.deleteLater()

    def test_multi_score_widget_average_and_updates(self):
        ms = MultiScoreWidget([("Quality", 4.0), ("Speed", 2.0)], showAverage=True)
        events = []
        ms.scoreChanged.connect(lambda k, v: events.append((k, v)))
        self.assertAlmostEqual(ms.averageScore(), 3.0)
        ms.setScore("Speed", 5.0)
        self.assertAlmostEqual(ms.averageScore(), 4.5)
        self.assertEqual(events, [("Speed", 5.0)])
        ms.addItem("value", "Value", 3.0)
        self.assertAlmostEqual(ms.averageScore(), 4.0)
        ms.setScores({"Quality": 5.0, "Speed": 5.0, "value": 5.0})
        self.assertAlmostEqual(ms.averageScore(), 5.0)
        ms.removeItem("value")
        self.assertEqual(len(ms.scores()), 2)
        ms.show()
        self.assertFalse(ms.grab().isNull())
        ms.clear()
        self.assertAlmostEqual(ms.averageScore(), 0.0)
        ms.close()
        ms.deleteLater()


class TestFeedbackColor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def test_oriented_and_flow_circle_color_pickers(self):
        colors = ["#ff0000", "#00ff00", "#0000ff", "#ffff00", "#00ffff", "#ff00ff"]
        hp = HorizontalCircleColorPicker(colors)
        vp = VerticalCircleColorPicker(colors)
        fp = FlowCircleColorPicker(colors)

        for picker in (hp, vp, fp):
            picker.setColor("#00ff00")
            self.assertEqual(picker.color(), QColor("#00ff00"))
            picker.addColor("#123456")
            self.assertIn(QColor("#123456"), picker.colors())
            picker.removeColor("#ff0000")
            self.assertNotIn(QColor("#ff0000"), picker.colors())

        # Flow picker wraps taller when narrow
        h_wide = fp.heightForWidth(400)
        h_narrow = fp.heightForWidth(90)
        self.assertGreater(h_narrow, h_wide)

        for picker in (hp, vp, fp):
            picker.resize(120 if picker is fp else 260, 120 if picker is vp else 80)
            picker.show()
            self.assertFalse(picker.grab().isNull())
            picker.close()
            picker.deleteLater()

    def test_custom_dropdown_color_palette_and_picker(self):
        pal = CustomDropDownColorPalette(
            FIF.PALETTE, color="#009faa",
            paletteColors=["#112233", "#445566"],
            customColors=["#aa0000"],
        )
        emitted = []
        pal.colorChanged.connect(emitted.append)
        pal.setColor("#336699")
        self.assertEqual(pal.color(), QColor("#336699"))
        self.assertEqual(emitted, [QColor("#336699")])
        pal.addCustomColor("#00aa00")
        self.assertEqual(len(pal.customColors), 2)

        view = pal.createPaletteView()
        self.assertFalse(view.grab().isNull())
        view.deleteLater()
        pal.show()
        self.assertFalse(pal.grab().isNull())
        pal.close()
        pal.deleteLater()

        picker = CustomDropDownColorPicker(
            "#009faa", title="Pick", customColors=["#ff8800"], enableAlpha=True
        )
        p_events = []
        picker.colorChanged.connect(p_events.append)
        picker.setColor("#112233")
        self.assertEqual(picker.color(), QColor("#112233"))
        self.assertEqual(p_events, [QColor("#112233")])
        self.assertTrue(picker.isEnableAlpha())
        pview = picker.createPickerView()
        self.assertFalse(pview.grab().isNull())
        pview.deleteLater()
        picker.show()
        self.assertFalse(picker.grab().isNull())
        picker.close()
        picker.deleteLater()

    def test_color_setting_cards_bidirectional_binding(self):
        cfg1 = ColorConfigItem("TestColorFeedback", "PaletteColor", "#009faa")
        card1 = ColorPaletteSettingCard(cfg1, FIF.PALETTE, "Palette", "Pick color")
        c1_events = []
        card1.colorChanged.connect(c1_events.append)

        # Card -> Config
        card1.colorPalette.colorSelected.emit(QColor("#ff5500"))
        self.assertEqual(qconfig.get(cfg1), QColor("#ff5500"))
        self.assertEqual(card1.color(), QColor("#ff5500"))

        # Config -> Card
        qconfig.set(cfg1, QColor("#2288ff"), save=False)
        self.assertEqual(card1.color(), QColor("#2288ff"))
        self.assertEqual(c1_events[-1], QColor("#2288ff"))

        cfg2 = ColorConfigItem("TestColorFeedback", "PickerColor", "#107c10")
        card2 = ColorPickerSettingCard(cfg2, FIF.PALETTE, "Picker", "Custom")
        card2.colorButton.setColor(QColor("#663399"), emitSignal=True)
        self.assertEqual(qconfig.get(cfg2), QColor("#663399"))
        qconfig.set(cfg2, QColor("#990033"), save=False)
        self.assertEqual(card2.color(), QColor("#990033"))

        cfg3 = ColorConfigItem("TestColorFeedback", "CustomPalette", "#333333")
        card3 = CustomColorPaletteSettingCard(
            cfg3, FIF.PALETTE, "Custom Palette",
            paletteColors=["#111111", "#222222"],
            showResetButton=True,
        )
        card3.setValue(QColor("#111111"))
        self.assertEqual(qconfig.get(cfg3), QColor("#111111"))
        card3.resetToDefault()
        self.assertEqual(qconfig.get(cfg3), QColor("#333333"))

        cfg4 = ColorConfigItem("TestColorFeedback", "CustomPicker", "#444444")
        card4 = CustomColorPickerSettingCard(
            cfg4, FIF.PALETTE, "Custom Picker",
            customColors=["#abcdef"], enableAlpha=True,
        )
        card4.setValue(QColor("#abcdef"))
        self.assertEqual(qconfig.get(cfg4), QColor("#abcdef"))
        card4.resetToDefault()
        self.assertEqual(qconfig.get(cfg4), QColor("#444444"))

        for c in (card1, card2, card3, card4):
            c.resize(420, 70)
            c.show()
            self.assertFalse(c.grab().isNull())
            c.close()
            c.deleteLater()


class TestFeedbackCardsAndSkeletons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def tearDown(self):
        qconfig.set(qconfig.themeMode, Theme.LIGHT, save=False)

    def test_accent_and_dashboard_cards(self):
        accent = AccentCardWidget(startColor="#0078d4", endColor="#00b7c3", angle=90)
        accent.resize(260, 120)
        clicks = []
        accent.clicked.connect(lambda: clicks.append(True))
        accent.show()
        self.assertFalse(accent.grab().isNull())
        QTest.mouseClick(accent, Qt.LeftButton)
        self.assertEqual(clicks, [True])
        accent.clearCustomGradient()
        qconfig.set(qconfig.themeMode, Theme.DARK, save=False)
        self.assertFalse(accent.grab().isNull())

        dash = DashboardCardWidget("Revenue", "$12,480", "Last 30 days", icon=FIF.SHOPPING_CART)
        dash.setTrend("+12.4%", isPositive=True)
        dash.resize(240, 120)
        dash.show()
        self.assertEqual(dash.title(), "Revenue")
        self.assertEqual(dash.value(), "$12,480")
        self.assertEqual(dash.trend(), "+12.4%")
        self.assertFalse(dash.grab().isNull())

        cdash = ContentDashboardCardWidget("Latency", "42ms", "P95", footerText="Updated now")
        body = QLabel("Sparkline placeholder", cdash)
        cdash.setContentWidget(body)
        cdash.resize(280, 180)
        cdash.show()
        self.assertEqual(cdash.footerText(), "Updated now")
        self.assertFalse(cdash.grab().isNull())

        for w in (accent, dash, cdash):
            w.close()
            w.deleteLater()

    def test_preset_skeletons_animation_lifecycle(self):
        article = ArticleSkeleton(showImage=True, showMeta=True, lineCount=4, animated=True)
        circle = CirclePersonaSkeleton(avatarSize=48, lineCount=2, showAction=True, animated=True)
        square = SquarePersonaSkeleton(avatarSize=48, avatarRadius=6, lineCount=2, showAction=True, animated=True)

        for skel in (article, circle, square):
            skel.resize(320, skel.sizeHint().height() or 220)
            skel.show()
            self.assertTrue(skel.isAnimated())
            self.assertFalse(skel.grab().isNull())
            skel.stop()
            self.assertFalse(skel.isAnimating())
            skel.start()
            self.assertTrue(skel.isAnimated())
            skel.hide()
            self.assertFalse(skel.isAnimating())
            skel.close()
            skel.deleteLater()


if __name__ == "__main__":
    unittest.main()
