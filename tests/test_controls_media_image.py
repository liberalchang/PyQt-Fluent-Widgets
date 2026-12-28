# coding:utf-8
"""Unit tests for image & avatar controls."""
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPoint, QPointF, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QImage,
    QMouseEvent,
    QPainterPath,
)
from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.components.widgets.media_image_tools import (
    AvatarPicker,
    CropShape,
    ImageComparisonSlider,
    ImageCropper,
    ImageMagnifierWidget,
    ImageWatermarkWidget,
    TextWatermarkWidget,
)


def _get_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _solid_image(w: int, h: int, color: QColor) -> QImage:
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(color)
    return img


class TestImageWatermarks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_text_watermark_widget(self):
        base = _solid_image(200, 120, QColor(240, 240, 240))
        w = TextWatermarkWidget("CONFIDENTIAL")
        w.resize(260, 160)
        w.setImage(base)
        w.setColor(QColor(220, 40, 40))
        w.setOpacity(0.8)
        w.setAngle(-20)
        w.setTiled(True)

        out = w.renderWatermarkedImage()
        self.assertEqual(out.size(), QSize(200, 120))
        self.assertNotEqual(out, base)

        w.setTiled(False)
        w.setAlignment(Qt.AlignBottom | Qt.AlignRight)
        w.setMargin(8)
        self.assertFalse(w.grab().isNull())

        qconfig.set(qconfig.themeMode, Theme.DARK)
        self.assertFalse(w.grab().isNull())
        qconfig.set(qconfig.themeMode, Theme.LIGHT)

    def test_image_watermark_widget(self):
        base = _solid_image(200, 120, QColor(255, 255, 255))
        mark = _solid_image(30, 30, QColor(0, 120, 215))
        w = ImageWatermarkWidget(watermark=mark)
        w.resize(260, 160)
        w.setImage(base)
        w.setOpacity(0.6)
        w.setWatermarkScale(1.2)
        w.setTiled(False)
        w.setAlignment(Qt.AlignCenter)

        out = w.renderWatermarkedImage()
        self.assertEqual(out.size(), QSize(200, 120))
        # Center pixel must be tinted blue by the watermark
        center = out.pixelColor(100, 60)
        self.assertGreater(center.blue(), center.red())

        w.setTiled(True)
        self.assertFalse(w.renderWatermarkedPixmap().isNull())
        self.assertFalse(w.grab().isNull())


class TestImageComparisonSlider(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_comparison_slider_and_orientation(self):
        s = ImageComparisonSlider(split_position=0.5)
        s.resize(300, 200)
        s.setBeforeImage(_solid_image(300, 200, QColor(200, 60, 60)))
        s.setAfterImage(_solid_image(300, 200, QColor(60, 120, 220)))
        s.setLabels("Original", "Upscaled")

        values = []
        s.splitPositionChanged.connect(values.append)

        # Clamping
        s.setSplitPosition(1.5)
        self.assertAlmostEqual(s.splitPosition(), 1.0)
        s.setSplitPosition(-0.5)
        self.assertAlmostEqual(s.splitPosition(), 0.0)

        # Horizontal mouse drag
        press = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(150, 100), QPointF(150, 100), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        s.mousePressEvent(press)
        self.assertAlmostEqual(s.splitPosition(), 0.5, places=1)
        rel = QMouseEvent(QMouseEvent.MouseButtonRelease, QPointF(150, 100), QPointF(150, 100), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        s.mouseReleaseEvent(rel)

        # Vertical orientation
        s.setOrientation(Qt.Vertical)
        self.assertEqual(s.orientation(), Qt.Vertical)
        self.assertFalse(s.grab().isNull())
        self.assertTrue(values)

        s.setEnabled(False)
        self.assertFalse(s.grab().isNull())


class TestImageCropper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_crop_shapes_and_alpha_mask(self):
        img = _solid_image(200, 200, QColor(30, 160, 90, 255))
        cropper = ImageCropper(shape=CropShape.RECTANGLE)
        cropper.resize(260, 260)
        cropper.setImage(img)
        cropper.setCropRect(QRectF(20, 20, 100, 100))

        rect_out = cropper.cropImage()
        self.assertEqual(rect_out.size(), QSize(100, 100))
        self.assertEqual(rect_out.pixelColor(0, 0).alpha(), 255)

        # Circle shape must mask out corners (transparent)
        cropper.setCropShape(CropShape.CIRCLE)
        circle_out = cropper.cropImage()
        self.assertEqual(circle_out.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(circle_out.pixelColor(50, 50).alpha(), 255)

        # Rounded rect masks far corner
        cropper.setCropShape(CropShape.ROUNDED_RECT)
        cropper.setCornerRadius(24)
        rr_out = cropper.cropImage()
        self.assertEqual(rr_out.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(rr_out.pixelColor(50, 50).alpha(), 255)

        # Polygon (diamond)
        cropper.setCropShape(CropShape.POLYGON)
        cropper.setPolygonPoints([QPointF(0.5, 0.0), QPointF(1.0, 0.5), QPointF(0.5, 1.0), QPointF(0.0, 0.5)])
        poly_out = cropper.cropImage()
        self.assertEqual(poly_out.pixelColor(2, 2).alpha(), 0)
        self.assertEqual(poly_out.pixelColor(50, 50).alpha(), 255)

        # Custom QPainterPath
        custom = QPainterPath()
        custom.addEllipse(QRectF(0.25, 0.25, 0.5, 0.5))
        cropper.setCropShape(CropShape.CUSTOM)
        cropper.setCustomPath(custom)
        cust_out = cropper.cropImage()
        self.assertEqual(cust_out.pixelColor(10, 10).alpha(), 0)
        self.assertEqual(cust_out.pixelColor(50, 50).alpha(), 255)
        self.assertFalse(cropper.grab().isNull())

    def test_crop_signals_and_freehand(self):
        cropper = ImageCropper(shape=CropShape.FREEHAND)
        cropper.resize(260, 260)
        cropper.setImage(_solid_image(200, 200, QColor(80, 100, 200)))
        changed = []
        cropper.cropRectChanged.connect(changed.append)
        cropper.setNormalizedCropRect(QRectF(0.1, 0.1, 0.8, 0.8))
        self.assertEqual(len(changed), 1)
        # Interactive drag move
        cropper.setCropShape(CropShape.RECTANGLE)
        cropper.setNormalizedCropRect(QRectF(0.2, 0.2, 0.4, 0.4))
        before_rect = cropper.cropRect()
        box = cropper._cropWidgetRect()
        start = box.center()
        end = QPointF(start.x() + 20, start.y() + 15)
        cropper.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, start, start, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        cropper.mouseMoveEvent(QMouseEvent(QMouseEvent.MouseMove, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        cropper.mouseReleaseEvent(QMouseEvent(QMouseEvent.MouseButtonRelease, end, end, Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        after_rect = cropper.cropRect()
        self.assertGreater(after_rect.left(), before_rect.left())
        self.assertGreater(after_rect.top(), before_rect.top())
        self.assertFalse(cropper.grab().isNull())


class TestImageMagnifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_magnifier_zoom_and_lens(self):
        m = ImageMagnifierWidget(zoom_factor=2.5, lens_radius=45)
        m.resize(300, 200)
        m.setImage(_solid_image(300, 200, QColor(120, 160, 220)))

        zooms = []
        m.zoomFactorChanged.connect(zooms.append)
        m.setZoomFactor(12.0)
        self.assertAlmostEqual(m.zoomFactor(), 10.0)
        m.setZoomFactor(0.2)
        self.assertAlmostEqual(m.zoomFactor(), 1.1)
        m.setZoomFactor(3.0)
        self.assertEqual(len(zooms), 3)

        m.setLensShape("square")
        m.setLensPosition(QPointF(150, 100))
        self.assertFalse(m.grab().isNull())
        m.setLensShape("circle")
        self.assertFalse(m.grab().isNull())


class TestAvatarPicker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_avatar_picker_select_crop_drop_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "avatar.png")
            src = _solid_image(180, 120, QColor(200, 100, 50))
            src.save(img_path)

            picker = AvatarPicker(size=96, shape=CropShape.CIRCLE, placeholder_text="XL")
            self.assertFalse(picker.grab().isNull())  # initials placeholder

            changed = []
            picker.avatarChanged.connect(changed.append)
            picker.setDialogHandler(lambda *args: img_path)
            self.assertTrue(picker.browse())
            self.assertEqual(picker.avatarPath(), os.path.normpath(img_path))
            av = picker.avatar()
            self.assertEqual(av.width(), av.height())  # cropped square circle
            self.assertEqual(av.pixelColor(0, 0).alpha(), 0)
            self.assertFalse(picker.grab().isNull())

            picker.clear()
            self.assertTrue(picker.avatar().isNull())

            # Drop image file onto AvatarPicker
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(img_path)])
            pos = QPoint(48, 48)
            enter = QDragEnterEvent(pos, Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
            picker.dragEnterEvent(enter)
            self.assertTrue(enter.isAccepted())
            drop = QDropEvent(QPointF(pos), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
            picker.dropEvent(drop)
            self.assertTrue(drop.isAccepted())
            self.assertFalse(picker.avatar().isNull())


if __name__ == "__main__":
    unittest.main()
