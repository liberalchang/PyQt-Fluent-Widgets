# coding:utf-8
"""Unit tests for AudiowaveformWidget, Carousels, TimeLineCard, and TimeLineWidget."""
import math
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QLabel

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.components.widgets.media_audio_waveform import AudiowaveformWidget
from qfluentwidgets.components.widgets.media_carousel import (
    HorizontalCarousel,
    SqueezeCarousel,
    VerticalCarousel,
)
from qfluentwidgets.components.widgets.media_timeline import (
    TimeLineCard,
    TimeLineWidget,
)


def _get_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class TestAudioWaveform(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_samples_styles_and_scrubbing(self):
        samples = [math.sin(i * 0.25) for i in range(128)]
        w = AudiowaveformWidget()
        w.resize(320, 80)
        self.assertFalse(w.grab().isNull())  # empty placeholder

        counts = []
        w.samplesChanged.connect(counts.append)
        w.setSamples(samples)
        self.assertEqual(len(w.samples()), 128)
        self.assertEqual(counts[-1], 128)

        w.appendSamples([0.5, -0.5])
        self.assertEqual(len(w.samples()), 130)

        for style in ("bars", "mirror", "line"):
            w.setWaveformStyle(style)
            w.setProgress(0.4)
            self.assertFalse(w.grab().isNull())

        # Fixed range scaling
        w.setSampleRange(-2.0, 2.0)
        self.assertFalse(w.isAutoScale())
        buckets = w._computeBuckets(10)
        self.assertEqual(len(buckets), 10)
        self.assertTrue(all(0.0 <= b <= 0.55 for b in buckets))

        # Progress clamping and keyboard scrubbing
        progs = []
        w.progressChanged.connect(progs.append)
        w.setProgress(1.5)
        self.assertAlmostEqual(w.progress(), 1.0)
        w.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Left, Qt.ShiftModifier))
        self.assertAlmostEqual(w.progress(), 0.9, places=2)
        self.assertTrue(progs)

        w.clearSamples()
        self.assertEqual(w.samples(), [])
        self.assertAlmostEqual(w.progress(), 0.0)


class TestCarousels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def _populate(self, carousel, n=3):
        labels = []
        for i in range(n):
            lbl = QLabel(f"Slide {i}")
            lbl.setAutoFillBackground(True)
            carousel.addWidget(lbl)
            labels.append(lbl)
        return labels

    def test_horizontal_carousel(self):
        c = HorizontalCarousel()
        c.resize(360, 200)
        self._populate(c, 3)
        changed = []
        c.currentIndexChanged.connect(changed.append)

        self.assertEqual(c.orientation(), Qt.Horizontal)
        self.assertEqual(c.currentIndex(), 0)

        c.next()
        self.assertEqual(c.currentIndex(), 1)
        c.next()
        self.assertEqual(c.currentIndex(), 2)
        c.next()  # loops
        self.assertEqual(c.currentIndex(), 0)
        c.previous()  # loops back
        self.assertEqual(c.currentIndex(), 2)

        c.setLoopEnabled(False)
        c.next()
        self.assertEqual(c.currentIndex(), 2)

        # Keyboard nav & auto-play toggle
        c.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Left, Qt.NoModifier))
        self.assertEqual(c.currentIndex(), 1)
        c.setAutoPlayInterval(500)
        c.setAutoPlay(True)
        self.assertTrue(c.isAutoPlay())
        self.assertFalse(c._autoTimer.isActive())
        c.show()
        self.assertTrue(c._autoTimer.isActive())
        c.hide()
        self.assertFalse(c._autoTimer.isActive())
        c.show()
        self.assertTrue(c._autoTimer.isActive())
        c.setAutoPlay(False)
        self.assertFalse(c.isAutoPlay())
        self.assertFalse(c.grab().isNull())
        self.assertTrue(changed)

    def test_vertical_carousel(self):
        c = VerticalCarousel()
        c.resize(240, 320)
        self._populate(c, 3)
        self.assertEqual(c.orientation(), Qt.Vertical)
        c.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Down, Qt.NoModifier))
        self.assertEqual(c.currentIndex(), 1)
        c.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Up, Qt.NoModifier))
        self.assertEqual(c.currentIndex(), 0)
        self.assertFalse(c.grab().isNull())

    def test_squeeze_carousel_proportions(self):
        c = SqueezeCarousel(orientation=Qt.Horizontal, squeeze_ratio=0.65, item_spacing=6)
        c.resize(400, 180)
        slides = self._populate(c, 3)
        c.show()
        c.setCurrentIndex(0, animate=False)
        self.app.processEvents()
        c._layoutSlides()
        self.assertGreater(slides[0].width(), slides[1].width())
        self.assertGreater(slides[0].width(), slides[2].width())
        self.assertTrue(all(s.isVisible() for s in slides))

        c.setCurrentIndex(2, animate=False)
        c._layoutSlides()
        self.assertGreater(slides[2].width(), slides[0].width())
        self.assertFalse(c.grab().isNull())

        # Remove slide updates currentIndex
        c.removeAt(2)
        self.assertEqual(c.count(), 2)
        self.assertEqual(c.currentIndex(), 1)
        c.close()


class TestTimeLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_timeline_card_and_widget(self):
        tl = TimeLineWidget()
        tl.resize(420, 360)
        clicked = []
        tl.itemClicked.connect(clicked.append)

        c0 = tl.addItem("Queued", "Job entered queue", "10:00", status="info")
        c1 = tl.addItem("Building", "Compiling modules", "10:02", icon=FIF.SYNC, status="accent")
        c2 = tl.addItem("Done", "All checks passed", "10:05", icon=FIF.COMPLETED, status="success")

        self.assertIsInstance(c0, TimeLineCard)
        self.assertEqual(tl.count(), 3)
        self.assertEqual(c1.title(), "Building")
        self.assertEqual(c2.status(), "success")

        # Click signal reports logical index
        c1.clicked.emit()
        self.assertEqual(clicked, [1])

        # Reverse order preserves logical indices
        tl.setReverseOrder(True)
        self.assertTrue(tl.isReverseOrder())
        self.assertEqual(tl.cardAt(0), c0)
        c2.clicked.emit()
        self.assertEqual(clicked[-1], 2)

        # Indicator side switch & offscreen render in light/dark themes
        tl.setIndicatorSide("right")
        self.assertFalse(tl.grab().isNull())
        qconfig.set(qconfig.themeMode, Theme.DARK)
        self.assertFalse(tl.grab().isNull())
        qconfig.set(qconfig.themeMode, Theme.LIGHT)

        removed = tl.removeItem(1)
        self.assertIs(removed, c1)
        self.assertEqual(tl.count(), 2)

        tl.clear()
        self.assertEqual(tl.count(), 0)


if __name__ == "__main__":
    unittest.main()
