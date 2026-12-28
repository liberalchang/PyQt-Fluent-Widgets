# coding:utf-8
"""Fluent image, watermark, comparison, cropper, magnifier, and avatar picker widgets."""
import math
import os
from enum import Enum
from typing import Callable, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QFont,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import drawFocusRing, paintIcon
from .button import PrimaryPushButton, PushButton

ImageLike = Union[QImage, QPixmap, str, None]
FileDialogHandler = Callable[[QWidget, str, str, str], str]


def _to_qimage(source: ImageLike) -> QImage:
    if source is None:
        return QImage()
    if isinstance(source, QImage):
        return QImage(source)
    if isinstance(source, QPixmap):
        return source.toImage() if not source.isNull() else QImage()
    if isinstance(source, str):
        if source and os.path.isfile(source):
            return QImage(source)
        return QImage()
    return QImage()


def _fit_rect(src_size: QSize, bounds: QRectF) -> QRectF:
    """Compute aspect-ratio-preserving centered rect for `src_size` inside `bounds`."""
    if src_size.width() <= 0 or src_size.height() <= 0 or bounds.width() <= 0 or bounds.height() <= 0:
        return QRectF()
    scale = min(bounds.width() / src_size.width(), bounds.height() / src_size.height())
    w = src_size.width() * scale
    h = src_size.height() * scale
    x = bounds.left() + (bounds.width() - w) / 2.0
    y = bounds.top() + (bounds.height() - h) / 2.0
    return QRectF(x, y, w, h)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _aligned_origin(outer: QRectF, item_w: float, item_h: float, alignment: Qt.AlignmentFlag, margin: float) -> QPointF:
    if alignment & Qt.AlignLeft:
        x = outer.left() + margin
    elif alignment & Qt.AlignRight:
        x = outer.right() - margin - item_w
    else:
        x = outer.left() + (outer.width() - item_w) / 2.0

    if alignment & Qt.AlignTop:
        y = outer.top() + margin
    elif alignment & Qt.AlignBottom:
        y = outer.bottom() - margin - item_h
    else:
        y = outer.top() + (outer.height() - item_h) / 2.0
    return QPointF(x, y)


class _WatermarkBase(QWidget):
    """Shared base for tiled or anchored image/text watermark rendering."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._image = QImage()
        self._opacity = 0.25
        self._angle = -30.0
        self._spacingX = 80
        self._spacingY = 60
        self._tiled = True
        self._alignment: Qt.AlignmentFlag = Qt.AlignBottom | Qt.AlignRight
        self._margin = 16
        self.setMinimumSize(160, 120)
        subscribe_material_surface(self, self.update)

    def image(self) -> QImage:
        """Return the base background QImage."""
        return QImage(self._image)

    def setImage(self, image: ImageLike):
        """Set the base background image from a QImage, QPixmap, or file path."""
        self._image = _to_qimage(image)
        self.update()

    def opacity(self) -> float:
        """Return watermark opacity in [0.0, 1.0]."""
        return self._opacity

    def setOpacity(self, opacity: float):
        """Set watermark opacity clamped to [0.0, 1.0]."""
        self._opacity = _clamp(opacity, 0.0, 1.0)
        self.update()

    def angle(self) -> float:
        """Return watermark rotation angle in degrees."""
        return self._angle

    def setAngle(self, angle: float):
        """Set watermark rotation angle in degrees."""
        self._angle = float(angle)
        self.update()

    def spacing(self) -> Tuple[int, int]:
        """Return `(horizontal_spacing, vertical_spacing)` in logical pixels."""
        return self._spacingX, self._spacingY

    def setSpacing(self, horizontal: int, vertical: int):
        """Set horizontal and vertical tile spacing."""
        self._spacingX = max(8, int(horizontal))
        self._spacingY = max(8, int(vertical))
        self.update()

    def isTiled(self) -> bool:
        """Return whether the watermark repeats across the canvas."""
        return self._tiled

    def setTiled(self, tiled: bool):
        """Enable tiled repeat mode or single anchored placement."""
        self._tiled = bool(tiled)
        self.update()

    def alignment(self) -> Qt.AlignmentFlag:
        """Return alignment used when `isTiled()` is False."""
        return self._alignment

    def setAlignment(self, alignment: Qt.AlignmentFlag):
        """Set alignment used when `isTiled()` is False."""
        self._alignment = alignment
        self.update()

    def margin(self) -> int:
        """Return edge margin in logical pixels for non-tiled placement."""
        return self._margin

    def setMargin(self, margin: int):
        """Set edge margin in logical pixels for non-tiled placement."""
        self._margin = max(0, int(margin))
        self.update()

    def _drawWatermark(self, painter: QPainter, target: QRectF):
        raise NotImplementedError

    def renderWatermarkedImage(self, size: Optional[QSize] = None) -> QImage:
        """Render the background image composited with the watermark into a QImage."""
        if not self._image.isNull() and size is None:
            out = QImage(self._image.size(), QImage.Format_ARGB32_Premultiplied)
        else:
            sz = size if (size and size.isValid()) else self.size()
            out = QImage(max(1, sz.width()), max(1, sz.height()), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        painter = QPainter(out)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        target = QRectF(0, 0, out.width(), out.height())
        if not self._image.isNull():
            draw_rect = _fit_rect(self._image.size(), target)
            painter.drawImage(draw_rect, self._image)
            self._drawWatermark(painter, draw_rect)
        else:
            self._drawWatermark(painter, target)
        painter.end()
        return out

    def renderWatermarkedPixmap(self, size: Optional[QSize] = None) -> QPixmap:
        """Render the watermarked result as a QPixmap."""
        return QPixmap.fromImage(self.renderWatermarkedImage(size))

    def sizeHint(self) -> QSize:
        return QSize(360, 240)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        clip = QPainterPath()
        clip.addRoundedRect(bounds, radius, radius)
        painter.save()
        painter.setClipPath(clip)
        painter.fillRect(bounds, bg)

        if not self._image.isNull():
            target = _fit_rect(self._image.size(), bounds.adjusted(1, 1, -1, -1))
            if not enabled:
                painter.setOpacity(0.55)
            painter.drawImage(target, self._image)
            painter.setOpacity(1.0)
            self._drawWatermark(painter, target)
        else:
            self._drawWatermark(painter, bounds)
        painter.restore()

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(bounds, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class ImageWatermarkWidget(_WatermarkBase):
    """Widget that overlays a tiled or positioned image watermark onto an image or surface."""

    def __init__(self, parent: Optional[QWidget] = None, *, watermark: ImageLike = None):
        super().__init__(parent)
        self._watermarkImage = _to_qimage(watermark)
        self._scale = 1.0

    def watermarkImage(self) -> QImage:
        """Return the watermark QImage."""
        return QImage(self._watermarkImage)

    def setWatermarkImage(self, image: ImageLike):
        """Set the watermark image from a QImage, QPixmap, or file path."""
        self._watermarkImage = _to_qimage(image)
        self.update()

    def watermarkScale(self) -> float:
        """Return scale multiplier applied to the watermark image."""
        return self._scale

    def setWatermarkScale(self, scale: float):
        """Set scale multiplier for the watermark image (clamped to [0.05, 8.0])."""
        self._scale = _clamp(scale, 0.05, 8.0)
        self.update()

    def _drawWatermark(self, painter: QPainter, target: QRectF):
        if self._watermarkImage.isNull() or self._opacity <= 0.0:
            return
        w = max(1.0, self._watermarkImage.width() * self._scale)
        h = max(1.0, self._watermarkImage.height() * self._scale)
        painter.save()
        painter.setClipRect(target)
        painter.setOpacity(self._opacity * (1.0 if self.isEnabled() else 0.5))

        if self._tiled:
            step_x = max(12.0, w + self._spacingX)
            step_y = max(12.0, h + self._spacingY)
            cx, cy = target.center().x(), target.center().y()
            diag = math.hypot(target.width(), target.height())
            painter.translate(cx, cy)
            painter.rotate(self._angle)
            half = diag / 2.0 + max(step_x, step_y)
            y = -half
            while y <= half:
                x = -half
                while x <= half:
                    painter.drawImage(QRectF(x, y, w, h), self._watermarkImage)
                    x += step_x
                y += step_y
        else:
            origin = _aligned_origin(target, w, h, self._alignment, float(self._margin))
            painter.translate(origin.x() + w / 2.0, origin.y() + h / 2.0)
            painter.rotate(self._angle)
            painter.drawImage(QRectF(-w / 2.0, -h / 2.0, w, h), self._watermarkImage)

        painter.restore()


class TextWatermarkWidget(_WatermarkBase):
    """Widget that overlays a tiled or positioned text watermark onto an image or surface."""

    def __init__(self, text: str = "WATERMARK", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._text = str(text)
        self._watermarkFont = getFont(16)
        self._watermarkFont.setBold(True)
        self._color: Optional[QColor] = None

    def text(self) -> str:
        """Return the watermark text."""
        return self._text

    def setText(self, text: str):
        """Set the watermark text."""
        self._text = str(text)
        self.update()

    def watermarkFont(self) -> QFont:
        """Return the font used to render watermark text."""
        return QFont(self._watermarkFont)

    def setWatermarkFont(self, font: QFont):
        """Set the font used to render watermark text."""
        self._watermarkFont = QFont(font)
        self.update()

    def color(self) -> QColor:
        """Return explicit watermark text color (invalid QColor means theme default)."""
        return QColor(self._color) if self._color is not None else QColor()

    def setColor(self, color: Optional[QColor]):
        """Set watermark text color (None reverts to theme primary text color)."""
        self._color = QColor(color) if (color is not None and QColor(color).isValid()) else None
        self.update()

    def _drawWatermark(self, painter: QPainter, target: QRectF):
        if not self._text or self._opacity <= 0.0:
            return
        color = QColor(self._color) if self._color is not None else semanticColor(
            SemanticColor.TEXT_PRIMARY, widget=self
        )
        painter.save()
        painter.setClipRect(target)
        painter.setFont(self._watermarkFont)
        painter.setPen(color)
        painter.setOpacity(self._opacity * (1.0 if self.isEnabled() else 0.5))

        fm = painter.fontMetrics()
        tw = max(12.0, float(fm.horizontalAdvance(self._text)))
        th = max(12.0, float(fm.height()))

        if self._tiled:
            step_x = max(24.0, tw + self._spacingX)
            step_y = max(20.0, th + self._spacingY)
            cx, cy = target.center().x(), target.center().y()
            diag = math.hypot(target.width(), target.height())
            painter.translate(cx, cy)
            painter.rotate(self._angle)
            half = diag / 2.0 + max(step_x, step_y)
            y = -half
            row = 0
            while y <= half:
                offset = (step_x / 2.0) if (row % 2 == 1) else 0.0
                x = -half - offset
                while x <= half:
                    painter.drawText(QRectF(x, y, tw + 4, th + 2), Qt.AlignLeft | Qt.AlignVCenter, self._text)
                    x += step_x
                y += step_y
                row += 1
        else:
            origin = _aligned_origin(target, tw, th, self._alignment, float(self._margin))
            painter.translate(origin.x() + tw / 2.0, origin.y() + th / 2.0)
            painter.rotate(self._angle)
            painter.drawText(QRectF(-tw / 2.0, -th / 2.0, tw + 4, th + 2), Qt.AlignCenter, self._text)

        painter.restore()


class ImageComparisonSlider(QWidget):
    """Before/after image comparison slider with draggable split divider."""

    splitPositionChanged = Signal(float)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        orientation: Qt.Orientation = Qt.Horizontal,
        split_position: float = 0.5,
    ):
        super().__init__(parent)
        self._before = QImage()
        self._after = QImage()
        self._orientation = orientation
        self._split = _clamp(split_position, 0.0, 1.0)
        self._beforeLabel = "Before"
        self._afterLabel = "After"
        self._labelsVisible = True
        self._dragging = False
        self._hovered = False

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(180, 120)
        subscribe_material_surface(self, self.update)

    def beforeImage(self) -> QImage:
        """Return the before QImage."""
        return QImage(self._before)

    def setBeforeImage(self, image: ImageLike):
        """Set the before image."""
        self._before = _to_qimage(image)
        self.update()

    def afterImage(self) -> QImage:
        """Return the after QImage."""
        return QImage(self._after)

    def setAfterImage(self, image: ImageLike):
        """Set the after image."""
        self._after = _to_qimage(image)
        self.update()

    def splitPosition(self) -> float:
        """Return the split position in [0.0, 1.0]."""
        return self._split

    def setSplitPosition(self, position: float):
        """Set the split position clamped to [0.0, 1.0]."""
        clamped = _clamp(position, 0.0, 1.0)
        if abs(clamped - self._split) > 1e-9:
            self._split = clamped
            self.update()
            self.splitPositionChanged.emit(self._split)

    def orientation(self) -> Qt.Orientation:
        """Return the divider sweep orientation (`Qt.Horizontal` or `Qt.Vertical`)."""
        return self._orientation

    def setOrientation(self, orientation: Qt.Orientation):
        """Set the divider sweep orientation."""
        if orientation != self._orientation:
            self._orientation = orientation
            self.update()

    def setLabels(self, before_text: str, after_text: str):
        """Set overlay label text for the before and after sides."""
        self._beforeLabel = str(before_text)
        self._afterLabel = str(after_text)
        self.update()

    def isLabelsVisible(self) -> bool:
        """Return whether before/after badge labels are visible."""
        return self._labelsVisible

    def setLabelsVisible(self, visible: bool):
        """Show or hide before/after badge labels."""
        self._labelsVisible = bool(visible)
        self.update()

    def _contentRect(self) -> QRectF:
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        ref = self._before if not self._before.isNull() else self._after
        if not ref.isNull():
            return _fit_rect(ref.size(), bounds)
        return bounds

    def _posToSplit(self, pos: QPointF) -> float:
        r = self._contentRect()
        if self._orientation == Qt.Horizontal:
            if r.width() <= 0:
                return 0.5
            return _clamp((pos.x() - r.left()) / r.width(), 0.0, 1.0)
        if r.height() <= 0:
            return 0.5
        return _clamp((pos.y() - r.top()) / r.height(), 0.0, 1.0)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self._dragging = True
            self.setSplitPosition(self._posToSplit(event.position()))
            self.setFocus()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging and self.isEnabled():
            self.setSplitPosition(self._posToSplit(event.position()))
            event.accept()
            return
        if self.isEnabled():
            self.setCursor(Qt.SplitHCursor if self._orientation == Qt.Horizontal else Qt.SplitVCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._dragging:
            self._dragging = False
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        step = 0.1 if (event.modifiers() & Qt.ShiftModifier) else 0.02
        if event.key() in (Qt.Key_Left, Qt.Key_Up):
            self.setSplitPosition(self._split - step)
            event.accept()
            return
        if event.key() in (Qt.Key_Right, Qt.Key_Down):
            self.setSplitPosition(self._split + step)
            event.accept()
            return
        if event.key() == Qt.Key_Home:
            self.setSplitPosition(0.0)
            event.accept()
            return
        if event.key() == Qt.Key_End:
            self.setSplitPosition(1.0)
            event.accept()
            return
        super().keyPressEvent(event)

    def sizeHint(self) -> QSize:
        return QSize(420, 260)

    def _drawLabelBadge(self, painter: QPainter, text: str, pos: QPointF):
        if not text:
            return
        painter.save()
        painter.setFont(getFont(11))
        fm = painter.fontMetrics()
        w = fm.horizontalAdvance(text) + 14
        h = fm.height() + 6
        rect = QRectF(pos.x(), pos.y(), w, h)
        bg = QColor(0, 0, 0, 145)
        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        accent = semanticColor(SemanticColor.ACCENT, widget=self)

        outer_clip = QPainterPath()
        outer_clip.addRoundedRect(bounds, radius, radius)
        painter.save()
        painter.setClipPath(outer_clip)
        painter.fillRect(bounds, bg)

        target = self._contentRect()
        if not enabled:
            painter.setOpacity(0.55)

        if not self._after.isNull():
            painter.drawImage(target, self._after)

        if self._orientation == Qt.Horizontal:
            split_x = target.left() + target.width() * self._split
            before_clip = QRectF(target.left(), target.top(), split_x - target.left(), target.height())
        else:
            split_y = target.top() + target.height() * self._split
            before_clip = QRectF(target.left(), target.top(), target.width(), split_y - target.top())

        if not self._before.isNull():
            painter.save()
            painter.setClipRect(before_clip, Qt.IntersectClip)
            painter.drawImage(target, self._before)
            painter.restore()

        painter.setOpacity(1.0)

        # Overlay labels
        if self._labelsVisible and not target.isEmpty():
            if self._orientation == Qt.Horizontal:
                self._drawLabelBadge(painter, self._beforeLabel, QPointF(target.left() + 8, target.top() + 8))
                fm = painter.fontMetrics()
                aw = fm.horizontalAdvance(self._afterLabel) + 14
                self._drawLabelBadge(painter, self._afterLabel, QPointF(target.right() - aw - 8, target.top() + 8))
            else:
                self._drawLabelBadge(painter, self._beforeLabel, QPointF(target.left() + 8, target.top() + 8))
                self._drawLabelBadge(painter, self._afterLabel, QPointF(target.left() + 8, target.bottom() - 30))

        # Divider line & circular handle
        line_color = accent if (self._dragging or self._hovered) and enabled else QColor(255, 255, 255, 230)
        handle_r = 14.0
        painter.setPen(QPen(line_color, 2.0))
        if self._orientation == Qt.Horizontal:
            hx = target.left() + target.width() * self._split
            hy = target.center().y()
            painter.drawLine(QPointF(hx, target.top()), QPointF(hx, target.bottom()))
            handle_rect = QRectF(hx - handle_r, hy - handle_r, handle_r * 2, handle_r * 2)
        else:
            hx = target.center().x()
            hy = target.top() + target.height() * self._split
            painter.drawLine(QPointF(target.left(), hy), QPointF(target.right(), hy))
            handle_rect = QRectF(hx - handle_r, hy - handle_r, handle_r * 2, handle_r * 2)

        painter.setBrush(accent if (self._dragging or self._hovered) and enabled else QColor(255, 255, 255))
        painter.setPen(QPen(QColor(0, 0, 0, 90), 1.0))
        painter.drawEllipse(handle_rect)

        arrow_color = QColor(255, 255, 255) if (self._dragging or self._hovered) and enabled else QColor(30, 30, 30)
        painter.setPen(QPen(arrow_color, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        cx, cy = handle_rect.center().x(), handle_rect.center().y()
        if self._orientation == Qt.Horizontal:
            painter.drawLine(QPointF(cx - 3, cy - 4), QPointF(cx - 7, cy))
            painter.drawLine(QPointF(cx - 7, cy), QPointF(cx - 3, cy + 4))
            painter.drawLine(QPointF(cx + 3, cy - 4), QPointF(cx + 7, cy))
            painter.drawLine(QPointF(cx + 7, cy), QPointF(cx + 3, cy + 4))
        else:
            painter.drawLine(QPointF(cx - 4, cy - 3), QPointF(cx, cy - 7))
            painter.drawLine(QPointF(cx, cy - 7), QPointF(cx + 4, cy - 3))
            painter.drawLine(QPointF(cx - 4, cy + 3), QPointF(cx, cy + 7))
            painter.drawLine(QPointF(cx, cy + 7), QPointF(cx + 4, cy + 3))

        painter.restore()

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(bounds, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class CropShape(Enum):
    """Supported output shapes for ImageCropper."""

    RECTANGLE = "rectangle"
    ROUNDED_RECT = "rounded_rect"
    CIRCLE = "circle"
    ELLIPSE = "ellipse"
    POLYGON = "polygon"
    FREEHAND = "freehand"
    CUSTOM = "custom"


class ImageCropper(QWidget):
    """Interactive image cropper supporting rectangle, circle, polygon, freehand, and custom path masks."""

    cropRectChanged = Signal(QRectF)
    cropShapeChanged = Signal(object)
    imageChanged = Signal(QImage)

    _HANDLE_RADIUS = 7.0

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        shape: CropShape = CropShape.RECTANGLE,
    ):
        super().__init__(parent)
        self._image = QImage()
        self._shape = shape
        self._cornerRadius = 16.0
        self._aspectRatio: Optional[float] = None
        self._cropNorm = QRectF(0.15, 0.15, 0.7, 0.7)  # normalized [0..1] in image space
        self._polygonNorm: List[QPointF] = [
            QPointF(0.5, 0.0),
            QPointF(0.95, 0.35),
            QPointF(0.78, 0.95),
            QPointF(0.22, 0.95),
            QPointF(0.05, 0.35),
        ]
        self._freehandNorm: List[QPointF] = []
        self._customPathNorm: Optional[QPainterPath] = None

        self._dragMode = ""  # "" | "move" | "tl" | "tr" | "bl" | "br" | "draw"
        self._dragStartPos = QPointF()
        self._dragStartNorm = QRectF()

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(180, 180)
        subscribe_material_surface(self, self.update)

    # --- Image & Shape API ---

    def image(self) -> QImage:
        """Return the loaded source QImage."""
        return QImage(self._image)

    def setImage(self, image: ImageLike):
        """Set the image to crop from a QImage, QPixmap, or file path."""
        self._image = _to_qimage(image)
        if not self._image.isNull():
            self._enforceAspectRatio()
        self.update()
        self.imageChanged.emit(QImage(self._image))

    def cropShape(self) -> CropShape:
        """Return the active crop mask shape."""
        return self._shape

    def setCropShape(self, shape: CropShape):
        """Set the crop mask shape (`CropShape`)."""
        if not isinstance(shape, CropShape):
            raise ValueError(f"Expected CropShape, got {shape!r}")
        if shape != self._shape:
            self._shape = shape
            if shape == CropShape.CIRCLE:
                self._aspectRatio = 1.0
                self._enforceAspectRatio()
            self.update()
            self.cropShapeChanged.emit(shape)

    def cornerRadius(self) -> float:
        """Return corner radius (px in output image) for `CropShape.ROUNDED_RECT`."""
        return self._cornerRadius

    def setCornerRadius(self, radius: float):
        """Set corner radius for `CropShape.ROUNDED_RECT`."""
        self._cornerRadius = max(0.0, float(radius))
        self.update()

    def aspectRatio(self) -> Optional[float]:
        """Return locked width/height aspect ratio, or None if free."""
        return self._aspectRatio

    def setAspectRatio(self, ratio: Optional[float]):
        """Lock crop box aspect ratio (`width / height`), or pass None to unlock."""
        self._aspectRatio = float(ratio) if (ratio is not None and ratio > 0) else None
        self._enforceAspectRatio()
        self.update()

    def setPolygonPoints(self, points: Sequence[QPointF]):
        """Set polygon vertices in normalized `[0..1]` crop-box coordinates."""
        self._polygonNorm = [QPointF(_clamp(p.x(), 0.0, 1.0), _clamp(p.y(), 0.0, 1.0)) for p in points]
        self.update()

    def polygonPoints(self) -> List[QPointF]:
        """Return polygon vertices in normalized crop-box coordinates."""
        return [QPointF(p) for p in self._polygonNorm]

    def setCustomPath(self, path: QPainterPath):
        """Set an arbitrary custom mask path in normalized `[0..1]` crop-box coordinates."""
        self._customPathNorm = QPainterPath(path) if path is not None else None
        self.update()

    def customPath(self) -> Optional[QPainterPath]:
        """Return a copy of the custom normalized mask path, if set."""
        return QPainterPath(self._customPathNorm) if self._customPathNorm is not None else None

    def normalizedCropRect(self) -> QRectF:
        """Return crop rectangle in normalized image coordinates `[0..1]`."""
        return QRectF(self._cropNorm)

    def setNormalizedCropRect(self, rect: QRectF):
        """Set crop rectangle in normalized image coordinates `[0..1]`."""
        x = _clamp(rect.left(), 0.0, 0.95)
        y = _clamp(rect.top(), 0.0, 0.95)
        w = _clamp(rect.width(), 0.05, 1.0 - x)
        h = _clamp(rect.height(), 0.05, 1.0 - y)
        self._cropNorm = QRectF(x, y, w, h)
        self._enforceAspectRatio()
        self.update()
        self.cropRectChanged.emit(self.cropRect())

    def cropRect(self) -> QRectF:
        """Return crop rectangle in source image pixel coordinates."""
        if self._image.isNull():
            return QRectF()
        iw, ih = float(self._image.width()), float(self._image.height())
        return QRectF(
            self._cropNorm.left() * iw,
            self._cropNorm.top() * ih,
            self._cropNorm.width() * iw,
            self._cropNorm.height() * ih,
        )

    def setCropRect(self, rect: QRectF):
        """Set crop rectangle in source image pixel coordinates."""
        if self._image.isNull():
            return
        iw, ih = float(self._image.width()), float(self._image.height())
        self.setNormalizedCropRect(
            QRectF(rect.left() / iw, rect.top() / ih, rect.width() / iw, rect.height() / ih)
        )

    def _enforceAspectRatio(self):
        if self._aspectRatio is None or self._image.isNull():
            return
        iw, ih = float(self._image.width()), float(self._image.height())
        if iw <= 0 or ih <= 0:
            return
        cx, cy = self._cropNorm.center().x(), self._cropNorm.center().y()
        pw = self._cropNorm.width() * iw
        ph = pw / self._aspectRatio
        if ph > self._cropNorm.height() * ih:
            ph = self._cropNorm.height() * ih
            pw = ph * self._aspectRatio
        nw = min(1.0, max(0.05, pw / iw))
        nh = min(1.0, max(0.05, ph / ih))
        nx = _clamp(cx - nw / 2.0, 0.0, 1.0 - nw)
        ny = _clamp(cy - nh / 2.0, 0.0, 1.0 - nh)
        self._cropNorm = QRectF(nx, ny, nw, nh)

    # --- Geometry & Mask helpers ---

    def _imageDisplayRect(self) -> QRectF:
        bounds = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        if self._image.isNull():
            return QRectF()
        return _fit_rect(self._image.size(), bounds)

    def _cropWidgetRect(self) -> QRectF:
        ir = self._imageDisplayRect()
        if ir.isEmpty():
            return QRectF()
        return QRectF(
            ir.left() + self._cropNorm.left() * ir.width(),
            ir.top() + self._cropNorm.top() * ir.height(),
            self._cropNorm.width() * ir.width(),
            self._cropNorm.height() * ir.height(),
        )

    def _buildShapePath(self, box: QRectF) -> QPainterPath:
        path = QPainterPath()
        if box.isEmpty():
            return path
        if self._shape == CropShape.RECTANGLE:
            path.addRect(box)
        elif self._shape == CropShape.ROUNDED_RECT:
            r = min(self._cornerRadius, box.width() / 2.0, box.height() / 2.0)
            path.addRoundedRect(box, r, r)
        elif self._shape == CropShape.CIRCLE:
            side = min(box.width(), box.height())
            c = box.center()
            path.addEllipse(QRectF(c.x() - side / 2.0, c.y() - side / 2.0, side, side))
        elif self._shape == CropShape.ELLIPSE:
            path.addEllipse(box)
        elif self._shape == CropShape.POLYGON:
            if len(self._polygonNorm) >= 3:
                pts = [QPointF(box.left() + p.x() * box.width(), box.top() + p.y() * box.height()) for p in self._polygonNorm]
                path.moveTo(pts[0])
                for pt in pts[1:]:
                    path.lineTo(pt)
                path.closeSubpath()
            else:
                path.addRect(box)
        elif self._shape == CropShape.FREEHAND:
            if len(self._freehandNorm) >= 3:
                pts = [QPointF(box.left() + p.x() * box.width(), box.top() + p.y() * box.height()) for p in self._freehandNorm]
                path.moveTo(pts[0])
                for pt in pts[1:]:
                    path.lineTo(pt)
                path.closeSubpath()
            else:
                path.addRect(box)
        elif self._shape == CropShape.CUSTOM:
            if self._customPathNorm is not None and not self._customPathNorm.isEmpty():
                from PySide6.QtGui import QTransform
                t = QTransform()
                t.translate(box.left(), box.top())
                t.scale(box.width(), box.height())
                path = t.map(self._customPathNorm)
            else:
                path.addRect(box)
        return path

    def cropImage(self) -> QImage:
        """Export the cropped region masked by the active shape as an ARGB32 QImage."""
        if self._image.isNull():
            return QImage()
        src_rect = self.cropRect().toAlignedRect().intersected(self._image.rect())
        if src_rect.isEmpty():
            return QImage()
        out = QImage(src_rect.size(), QImage.Format_ARGB32)
        out.fill(Qt.transparent)
        painter = QPainter(out)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        local_box = QRectF(0, 0, src_rect.width(), src_rect.height())
        painter.setClipPath(self._buildShapePath(local_box))
        painter.drawImage(local_box, self._image, QRectF(src_rect))
        painter.end()
        return out

    def cropPixmap(self) -> QPixmap:
        """Export the cropped region masked by the active shape as a QPixmap."""
        return QPixmap.fromImage(self.cropImage())

    # --- Mouse & Keyboard interaction ---

    def _hitHandle(self, pos: QPointF, box: QRectF) -> str:
        corners = {
            "tl": box.topLeft(),
            "tr": box.topRight(),
            "bl": box.bottomLeft(),
            "br": box.bottomRight(),
        }
        for name, pt in corners.items():
            if math.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= self._HANDLE_RADIUS + 4:
                return name
        return ""

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() != Qt.LeftButton or not self.isEnabled() or self._image.isNull():
            super().mousePressEvent(event)
            return
        pos = event.position()
        box = self._cropWidgetRect()
        if self._shape == CropShape.FREEHAND and box.contains(pos):
            self._dragMode = "draw"
            self._freehandNorm = [
                QPointF(_clamp((pos.x() - box.left()) / max(1.0, box.width()), 0.0, 1.0),
                        _clamp((pos.y() - box.top()) / max(1.0, box.height()), 0.0, 1.0))
            ]
            self.update()
            event.accept()
            return
        handle = self._hitHandle(pos, box)
        if handle:
            self._dragMode = handle
        elif box.contains(pos):
            self._dragMode = "move"
        else:
            self._dragMode = ""
        self._dragStartPos = pos
        self._dragStartNorm = QRectF(self._cropNorm)
        self.setFocus()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if not self.isEnabled() or self._image.isNull():
            super().mouseMoveEvent(event)
            return
        pos = event.position()
        ir = self._imageDisplayRect()
        if not self._dragMode or ir.isEmpty():
            box = self._cropWidgetRect()
            h = self._hitHandle(pos, box)
            if h in ("tl", "br"):
                self.setCursor(Qt.SizeFDiagCursor)
            elif h in ("tr", "bl"):
                self.setCursor(Qt.SizeBDiagCursor)
            elif box.contains(pos):
                self.setCursor(Qt.CrossCursor if self._shape == CropShape.FREEHAND else Qt.SizeAllCursor)
            else:
                self.setCursor(Qt.ArrowCursor)
            super().mouseMoveEvent(event)
            return

        if self._dragMode == "draw":
            box = self._cropWidgetRect()
            nx = _clamp((pos.x() - box.left()) / max(1.0, box.width()), 0.0, 1.0)
            ny = _clamp((pos.y() - box.top()) / max(1.0, box.height()), 0.0, 1.0)
            self._freehandNorm.append(QPointF(nx, ny))
            self.update()
            event.accept()
            return

        dx = (pos.x() - self._dragStartPos.x()) / max(1.0, ir.width())
        dy = (pos.y() - self._dragStartPos.y()) / max(1.0, ir.height())
        s = self._dragStartNorm

        if self._dragMode == "move":
            nx = _clamp(s.left() + dx, 0.0, 1.0 - s.width())
            ny = _clamp(s.top() + dy, 0.0, 1.0 - s.height())
            self._cropNorm = QRectF(nx, ny, s.width(), s.height())
        else:
            left, top, right, bottom = s.left(), s.top(), s.right(), s.bottom()
            if "l" in self._dragMode:
                left = _clamp(left + dx, 0.0, right - 0.05)
            if "r" in self._dragMode:
                right = _clamp(right + dx, left + 0.05, 1.0)
            if "t" in self._dragMode:
                top = _clamp(top + dy, 0.0, bottom - 0.05)
            if "b" in self._dragMode:
                bottom = _clamp(bottom + dy, top + 0.05, 1.0)
            self._cropNorm = QRectF(left, top, right - left, bottom - top)
            self._enforceAspectRatio()

        self.update()
        self.cropRectChanged.emit(self.cropRect())
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._dragMode:
            self._dragMode = ""
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled() or self._image.isNull():
            event.ignore()
            return
        step = 0.05 if (event.modifiers() & Qt.ShiftModifier) else 0.01
        dx = dy = 0.0
        if event.key() == Qt.Key_Left:
            dx = -step
        elif event.key() == Qt.Key_Right:
            dx = step
        elif event.key() == Qt.Key_Up:
            dy = -step
        elif event.key() == Qt.Key_Down:
            dy = step
        else:
            super().keyPressEvent(event)
            return
        nx = _clamp(self._cropNorm.left() + dx, 0.0, 1.0 - self._cropNorm.width())
        ny = _clamp(self._cropNorm.top() + dy, 0.0, 1.0 - self._cropNorm.height())
        self._cropNorm.moveTo(nx, ny)
        self.update()
        self.cropRectChanged.emit(self.cropRect())
        event.accept()

    def sizeHint(self) -> QSize:
        return QSize(360, 280)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        accent = semanticColor(SemanticColor.ACCENT, widget=self)

        outer_clip = QPainterPath()
        outer_clip.addRoundedRect(bounds, radius, radius)
        painter.save()
        painter.setClipPath(outer_clip)
        painter.fillRect(bounds, bg)

        ir = self._imageDisplayRect()
        if not ir.isEmpty():
            if not enabled:
                painter.setOpacity(0.55)
            painter.drawImage(ir, self._image)
            painter.setOpacity(1.0)

            box = self._cropWidgetRect()
            shape_path = self._buildShapePath(box)

            # Darkened overlay outside crop shape
            overlay = QPainterPath()
            overlay.addRect(ir)
            overlay.setFillRule(Qt.OddEvenFill)
            overlay.addPath(shape_path)
            painter.fillPath(overlay, QColor(0, 0, 0, 125))

            # Crop outline
            painter.setPen(QPen(accent if enabled else border, 2.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(shape_path)

            # Corner handles
            for pt in (box.topLeft(), box.topRight(), box.bottomLeft(), box.bottomRight()):
                painter.setBrush(QColor(255, 255, 255))
                painter.setPen(QPen(accent if enabled else border, 1.5))
                painter.drawEllipse(pt, self._HANDLE_RADIUS - 1.5, self._HANDLE_RADIUS - 1.5)
        else:
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
            painter.setFont(getFont(12))
            painter.drawText(bounds, Qt.AlignCenter, "No image loaded")

        painter.restore()
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(bounds, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class ImageMagnifierWidget(QWidget):
    """Image viewer with an interactive magnifying lens loupe."""

    zoomFactorChanged = Signal(float)
    lensPositionChanged = Signal(QPointF)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        zoom_factor: float = 2.0,
        lens_radius: float = 56.0,
    ):
        super().__init__(parent)
        self._image = QImage()
        self._zoomFactor = _clamp(zoom_factor, 1.1, 10.0)
        self._lensRadius = max(20.0, float(lens_radius))
        self._lensShape = "circle"  # "circle" | "square"
        self._lensVisible = True
        self._lensActive = False
        self._lensPos = QPointF(-1, -1)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(180, 120)
        subscribe_material_surface(self, self.update)

    def image(self) -> QImage:
        """Return the displayed QImage."""
        return QImage(self._image)

    def setImage(self, image: ImageLike):
        """Set the image to inspect."""
        self._image = _to_qimage(image)
        self.update()

    def zoomFactor(self) -> float:
        """Return magnification factor."""
        return self._zoomFactor

    def setZoomFactor(self, factor: float):
        """Set magnification factor clamped to [1.1, 10.0]."""
        val = _clamp(factor, 1.1, 10.0)
        if abs(val - self._zoomFactor) > 1e-6:
            self._zoomFactor = val
            self.update()
            self.zoomFactorChanged.emit(self._zoomFactor)

    def lensRadius(self) -> float:
        """Return lens radius in logical pixels."""
        return self._lensRadius

    def setLensRadius(self, radius: float):
        """Set lens radius in logical pixels."""
        self._lensRadius = max(20.0, float(radius))
        self.update()

    def lensShape(self) -> str:
        """Return lens shape (`'circle'` or `'square'`)."""
        return self._lensShape

    def setLensShape(self, shape: str):
        """Set lens shape (`'circle'` or `'square'`)."""
        s = str(shape).strip().lower()
        if s not in ("circle", "square"):
            raise ValueError(f"Unsupported lens shape: {shape!r}")
        self._lensShape = s
        self.update()

    def isLensVisible(self) -> bool:
        """Return whether the magnifying lens is enabled."""
        return self._lensVisible

    def setLensVisible(self, visible: bool):
        """Enable or disable the magnifying lens overlay."""
        self._lensVisible = bool(visible)
        self.update()

    def lensPosition(self) -> QPointF:
        """Return the last lens center position in widget coordinates."""
        return QPointF(self._lensPos)

    def setLensPosition(self, pos: QPointF):
        """Programmatically position the magnifying lens center."""
        self._lensPos = QPointF(pos)
        self._lensActive = True
        self.update()
        self.lensPositionChanged.emit(QPointF(self._lensPos))

    def _imageRect(self) -> QRectF:
        if self._image.isNull():
            return QRectF()
        return _fit_rect(self._image.size(), QRectF(self.rect()).adjusted(2, 2, -2, -2))

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.isEnabled() and not self._image.isNull():
            self._lensPos = event.position()
            self._lensActive = self._imageRect().contains(self._lensPos)
            self.update()
            self.lensPositionChanged.emit(QPointF(self._lensPos))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._lensActive = False
        self.update()
        super().leaveEvent(event)

    def wheelEvent(self, event: QWheelEvent):
        if self.isEnabled() and not self._image.isNull():
            delta = 0.25 if event.angleDelta().y() > 0 else -0.25
            self.setZoomFactor(self._zoomFactor + delta)
            event.accept()
            return
        super().wheelEvent(event)

    def sizeHint(self) -> QSize:
        return QSize(400, 260)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        accent = semanticColor(SemanticColor.ACCENT, widget=self)

        outer_clip = QPainterPath()
        outer_clip.addRoundedRect(bounds, radius, radius)
        painter.save()
        painter.setClipPath(outer_clip)
        painter.fillRect(bounds, bg)

        ir = self._imageRect()
        if not ir.isEmpty():
            if not enabled:
                painter.setOpacity(0.55)
            painter.drawImage(ir, self._image)
            painter.setOpacity(1.0)

            if enabled and self._lensVisible and self._lensActive and ir.contains(self._lensPos):
                r = self._lensRadius
                lens_rect = QRectF(self._lensPos.x() - r, self._lensPos.y() - r, r * 2, r * 2)
                lens_path = QPainterPath()
                if self._lensShape == "circle":
                    lens_path.addEllipse(lens_rect)
                else:
                    lens_path.addRoundedRect(lens_rect, 10, 10)

                # Compute source rect in image coordinates
                nx = (self._lensPos.x() - ir.left()) / max(1.0, ir.width())
                ny = (self._lensPos.y() - ir.top()) / max(1.0, ir.height())
                img_cx = nx * self._image.width()
                img_cy = ny * self._image.height()
                scale_x = self._image.width() / max(1.0, ir.width())
                scale_y = self._image.height() / max(1.0, ir.height())
                src_w = (r * 2 * scale_x) / self._zoomFactor
                src_h = (r * 2 * scale_y) / self._zoomFactor
                src_rect = QRectF(img_cx - src_w / 2.0, img_cy - src_h / 2.0, src_w, src_h)

                painter.save()
                painter.setClipPath(lens_path)
                painter.fillRect(lens_rect, bg)
                painter.drawImage(lens_rect, self._image, src_rect)
                # Subtle crosshair
                painter.setPen(QPen(QColor(255, 255, 255, 160), 1.0))
                painter.drawLine(QPointF(self._lensPos.x() - 6, self._lensPos.y()), QPointF(self._lensPos.x() + 6, self._lensPos.y()))
                painter.drawLine(QPointF(self._lensPos.x(), self._lensPos.y() - 6), QPointF(self._lensPos.x(), self._lensPos.y() + 6))
                painter.restore()

                painter.setPen(QPen(accent, 2.0))
                painter.setBrush(Qt.NoBrush)
                painter.drawPath(lens_path)

                # Zoom badge
                badge = f"{self._zoomFactor:.1f}x"
                painter.setFont(getFont(10))
                br = QRectF(self._lensPos.x() - 20, lens_rect.bottom() - 20, 40, 16)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(0, 0, 0, 160))
                painter.drawRoundedRect(br, 4, 4)
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(br, Qt.AlignCenter, badge)

        painter.restore()
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(bounds, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class _AvatarCropDialog(QDialog):
    """Modal dialog hosting an ImageCropper to crop an avatar image."""

    def __init__(self, image: QImage, shape: CropShape, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Crop Avatar"))
        self.resize(420, 460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.cropper = ImageCropper(self, shape=shape)
        self.cropper.setImage(image)
        if shape in (CropShape.CIRCLE, CropShape.ROUNDED_RECT):
            self.cropper.setAspectRatio(1.0)
        layout.addWidget(self.cropper, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.cancelButton = PushButton(self.tr("Cancel"), self)
        self.cancelButton.clicked.connect(self.reject)
        self.applyButton = PrimaryPushButton(self.tr("Apply"), self)
        self.applyButton.clicked.connect(self.accept)
        btn_row.addWidget(self.cancelButton)
        btn_row.addWidget(self.applyButton)
        layout.addLayout(btn_row)

    def croppedImage(self) -> QImage:
        return self.cropper.cropImage()


class AvatarPicker(QWidget):
    """Fluent avatar selector with drag-and-drop, browse dialog, and built-in cropper."""

    avatarChanged = Signal(QImage)
    fileSelected = Signal(str)
    cleared = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        size: int = 96,
        shape: CropShape = CropShape.CIRCLE,
        placeholder_text: str = "",
    ):
        super().__init__(parent)
        self._avatarSize = max(40, int(size))
        self._shape = shape
        self._placeholderText = str(placeholder_text)
        self._rawImage = QImage()
        self._avatarImage = QImage()
        self._avatarPath = ""
        self._hovered = False
        self._dragging = False
        self._dialogHandler: Optional[FileDialogHandler] = None
        self._autoCropOnSelect = False

        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(self._avatarSize + 12, self._avatarSize + 12)
        subscribe_material_surface(self, self.update)

    def avatarSize(self) -> int:
        """Return logical avatar diameter/size in pixels."""
        return self._avatarSize

    def setAvatarSize(self, size: int):
        """Set logical avatar diameter/size in pixels."""
        self._avatarSize = max(40, int(size))
        self.setFixedSize(self._avatarSize + 12, self._avatarSize + 12)
        self.update()

    def shape(self) -> CropShape:
        """Return avatar display/crop shape."""
        return self._shape

    def setShape(self, shape: CropShape):
        """Set avatar display/crop shape (`CropShape.CIRCLE`, `ROUNDED_RECT`, etc.)."""
        self._shape = shape
        self.update()

    def placeholderText(self) -> str:
        """Return fallback initials/text shown when no avatar is set."""
        return self._placeholderText

    def setPlaceholderText(self, text: str):
        """Set fallback initials/text shown when no avatar is set."""
        self._placeholderText = str(text)
        self.update()

    def avatar(self) -> QImage:
        """Return the current avatar QImage."""
        return QImage(self._avatarImage)

    def avatarPixmap(self) -> QPixmap:
        """Return the current avatar as a QPixmap."""
        return QPixmap.fromImage(self._avatarImage) if not self._avatarImage.isNull() else QPixmap()

    def avatarPath(self) -> str:
        """Return the source file path of the last loaded avatar."""
        return self._avatarPath

    def setAutoCropOnSelect(self, enabled: bool):
        """If True, automatically opens the crop dialog after selecting a file."""
        self._autoCropOnSelect = bool(enabled)

    def isAutoCropOnSelect(self) -> bool:
        """Return whether selecting a file automatically opens the crop dialog."""
        return self._autoCropOnSelect

    def setDialogHandler(self, handler: Optional[FileDialogHandler]):
        """Inject a custom file selection handler `(parent, title, dir, filter) -> str`."""
        self._dialogHandler = handler

    def setAvatar(self, image: ImageLike, *, crop_shape: bool = True) -> bool:
        """Set the avatar from a QImage, QPixmap, or image file path."""
        img = _to_qimage(image)
        if img.isNull():
            return False
        if isinstance(image, str):
            self._avatarPath = os.path.normpath(image)
            self.fileSelected.emit(self._avatarPath)
        self._rawImage = QImage(img)
        if crop_shape:
            cropper = ImageCropper(shape=self._shape)
            cropper.setImage(img)
            side = min(img.width(), img.height())
            x = (img.width() - side) / 2.0
            y = (img.height() - side) / 2.0
            cropper.setCropRect(QRectF(x, y, side, side))
            self._avatarImage = cropper.cropImage()
        else:
            self._avatarImage = QImage(img)
        self.update()
        self.avatarChanged.emit(QImage(self._avatarImage))
        return True

    def setAvatarPath(self, path: str) -> bool:
        """Load an avatar image from `path`."""
        if not path or not os.path.isfile(path):
            return False
        ok = self.setAvatar(path)
        if ok and self._autoCropOnSelect:
            self.openCropDialog()
        return ok

    def clear(self):
        """Clear the current avatar image and path."""
        had = not self._avatarImage.isNull() or bool(self._avatarPath)
        self._rawImage = QImage()
        self._avatarImage = QImage()
        self._avatarPath = ""
        self.update()
        if had:
            self.cleared.emit()
            self.avatarChanged.emit(QImage())

    def browse(self) -> bool:
        """Open a file picker dialog (or injected handler) to select an avatar image."""
        if not self.isEnabled():
            return False
        flt = "Images (*.png *.jpg *.jpeg *.bmp *.webp);;All Files (*)"
        if self._dialogHandler is not None:
            path = self._dialogHandler(self, self.tr("Select Avatar"), "", flt)
        else:
            path, _ = QFileDialog.getOpenFileName(self, self.tr("Select Avatar"), "", flt)
        if not path:
            return False
        return self.setAvatarPath(path)

    def openCropDialog(self) -> bool:
        """Open an interactive crop dialog for the current image. Returns True if accepted."""
        source = self._rawImage if not self._rawImage.isNull() else self._avatarImage
        if source.isNull():
            return False
        dlg = _AvatarCropDialog(source, self._shape, self.window())
        if dlg.exec() == QDialog.Accepted:
            cropped = dlg.croppedImage()
            if not cropped.isNull():
                self._avatarImage = cropped
                self.update()
                self.avatarChanged.emit(QImage(self._avatarImage))
                return True
        return False

    # --- Drag & drop ---

    def _firstImagePath(self, mime: Optional[QMimeData]) -> str:
        if mime is None or not mime.hasUrls():
            return ""
        exts = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}
        for url in mime.urls():
            if url.isLocalFile():
                p = url.toLocalFile()
                if os.path.isfile(p) and os.path.splitext(p)[1].lower() in exts:
                    return p
        return ""

    def dragEnterEvent(self, event: QDragEnterEvent):
        if self.isEnabled() and self._firstImagePath(event.mimeData()):
            self._dragging = True
            self.update()
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self._dragging = False
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._dragging = False
        if not self.isEnabled():
            event.ignore()
            return
        path = self._firstImagePath(event.mimeData())
        if path and self.setAvatarPath(path):
            event.acceptProposedAction()
        else:
            event.ignore()
        self.update()

    # --- Events ---

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.browse()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.browse()
            event.accept()
            return
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.clear()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        enabled = self.isEnabled()
        rect = QRectF(6, 6, self._avatarSize, self._avatarSize)
        accent = semanticColor(SemanticColor.ACCENT, widget=self)
        bg = semanticColor(
            SemanticColor.BG_ALT if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = accent if (self._dragging or (self._hovered and enabled)) else semanticColor(
            SemanticColor.BORDER_STRONG if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        fg = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )

        clip = QPainterPath()
        if self._shape == CropShape.CIRCLE:
            clip.addEllipse(rect)
            focus_r = self._avatarSize / 2.0 + 4.0
        elif self._shape == CropShape.ROUNDED_RECT:
            clip.addRoundedRect(rect, 12, 12)
            focus_r = 14.0
        else:
            clip.addRect(rect)
            focus_r = 6.0

        painter.save()
        painter.setClipPath(clip)
        painter.fillRect(rect, bg)
        if not self._avatarImage.isNull():
            if not enabled:
                painter.setOpacity(0.55)
            painter.drawImage(rect, self._avatarImage)
            painter.setOpacity(1.0)
        elif self._placeholderText:
            f = getFont(max(12, int(self._avatarSize * 0.34)))
            f.setBold(True)
            painter.setFont(f)
            painter.setPen(fg)
            painter.drawText(rect, Qt.AlignCenter, self._placeholderText[:2].upper())
        else:
            s = self._avatarSize * 0.38
            paintIcon(FIF.PEOPLE, painter, QRectF(rect.center().x() - s / 2, rect.center().y() - s / 2, s, s), color=fg, enabled=enabled)

        if self._hovered and enabled:
            painter.fillRect(rect, QColor(0, 0, 0, 95))
            s = self._avatarSize * 0.28
            paintIcon(FIF.CAMERA, painter, QRectF(rect.center().x() - s / 2, rect.center().y() - s / 2, s, s), color=QColor(255, 255, 255), enabled=True)
        painter.restore()

        painter.setPen(QPen(border, 2.0 if self._dragging else 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(clip)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, rect.adjusted(-3, -3, 3, 3), focus_r, self)
