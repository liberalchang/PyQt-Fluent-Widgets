# coding:utf-8
"""Extended Fluent push and tool button variants.

Provides 12 distinct button classes:
- ``FilledPushButton``, ``FilledToolButton``
- ``OutlinedPushButton``, ``OutlinedToolButton``
- ``TextPushButton``, ``TextToolButton``
- ``RoundPushButton``, ``RoundToolButton``
- ``TransparentCircleToolButton``
- ``HyperlinkToolButton``
- ``GlassPushButton``
- ``LuminaPushButton``
"""
from typing import Optional, Tuple, Union

from PySide6.QtCore import Property, QPointF, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from ...common.color import FluentSystemColor, autoFallbackThemeColor
from ...common.icon import FluentIconBase, drawIcon, isDarkTheme
from ...common.material_surface import (
    paint_focus_ring,
)
from ...common.overload import singledispatchmethod
from ...common.style_sheet import ThemeColor, themeColor
from .button import PushButton, ToolButton


def _resolve_semantic_accent(variant: str) -> QColor:
    """Resolve base color for a semantic button variant name."""
    key = str(variant or "accent").strip().lower()
    if key in ("success", "ok"):
        return FluentSystemColor.SUCCESS_FOREGROUND.color()
    if key in ("warning", "warn"):
        return FluentSystemColor.CAUTION_FOREGROUND.color()
    if key in ("error", "danger", "critical"):
        return FluentSystemColor.CRITICAL_FOREGROUND.color()
    if key == "info":
        return QColor("#60cdff") if isDarkTheme() else QColor("#0078d4")
    if key in ("neutral", "default"):
        return QColor("#e0e0e0") if isDarkTheme() else QColor("#404040")
    return themeColor()


def _contrast_foreground(bg: QColor) -> QColor:
    """Pick black or white foreground for readable contrast on ``bg``."""
    luma = 0.299 * bg.red() + 0.587 * bg.green() + 0.114 * bg.blue()
    return QColor(0, 0, 0) if luma > 155 else QColor(255, 255, 255)


def _with_alpha(color: QColor, alpha: int) -> QColor:
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _draw_tinted_icon(icon, painter: QPainter, rect: QRectF, fg: QColor, enabled: bool):
    if icon is None:
        return
    if isinstance(icon, QIcon) and icon.isNull():
        return
    painter.save()
    if not enabled:
        painter.setOpacity(0.4)
    if isinstance(icon, FluentIconBase):
        try:
            icon.render(painter, rect, fill=fg.name())
        except Exception:
            drawIcon(icon, painter, rect)
    else:
        drawIcon(icon, painter, rect)
    painter.restore()


class _VariantPushButtonBase(PushButton):
    """Base for custom-painted push button variants keeping icon/text layout crisp."""

    def _paintTextAndIcon(self, painter: QPainter, fg: QColor):
        has_icon = not self.icon().isNull()
        text = self.text()
        fm = self.fontMetrics()
        iw, ih = self.iconSize().width(), self.iconSize().height()
        gap = 8 if (has_icon and text) else 0
        tw = fm.horizontalAdvance(text) if text else 0
        content_w = (iw if has_icon else 0) + gap + tw
        x = (self.width() - content_w) / 2.0

        if has_icon:
            iy = (self.height() - ih) / 2.0
            _draw_tinted_icon(self._icon, painter, QRectF(x, iy, iw, ih), fg, self.isEnabled())
            x += iw + gap

        if text:
            painter.setFont(self.font())
            painter.setPen(fg)
            painter.drawText(
                QRectF(x, 0, max(0.0, tw + 4.0), self.height()),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                text,
            )


class _VariantToolButtonBase(ToolButton):
    """Base for custom-painted tool button variants."""

    def _paintCenteredIcon(self, painter: QPainter, fg: QColor):
        if self._icon is None:
            return
        w, h = self.iconSize().width(), self.iconSize().height()
        rect = QRectF((self.width() - w) / 2.0, (self.height() - h) / 2.0, w, h)
        _draw_tinted_icon(self._icon, painter, rect, fg, self.isEnabled())


# ======================================================================
# 1 & 2. FilledPushButton / FilledToolButton
# ======================================================================

class FilledPushButton(_VariantPushButtonBase):
    """Solid filled push button supporting semantic variants (accent, success, warning, error, info, neutral)."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 6.0
        self._lightFill = QColor()
        self._darkFill = QColor()
        self.setMinimumHeight(32)

    def variant(self) -> str:
        """Return semantic fill variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic fill variant (accent, success, warning, error, info, neutral)."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def borderRadius(self) -> float:
        """Return button corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set button corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setFillColor(self, light, dark):
        """Override the base fill color for light/dark themes."""
        self._lightFill = QColor(light)
        self._darkFill = QColor(dark)
        self.update()

    def _effectiveFill(self) -> QColor:
        if self._lightFill.isValid() or self._darkFill.isValid():
            return autoFallbackThemeColor(self._lightFill, self._darkFill)
        return _resolve_semantic_accent(self._variant)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 36) if is_dark else QColor(0, 0, 0, 32)
            fg = QColor(255, 255, 255, 108) if is_dark else QColor(0, 0, 0, 100)
        else:
            base = self._effectiveFill()
            if self.isPressed or self.isDown():
                bg = base.darker(118)
            elif self.isHover:
                bg = base.lighter(110) if is_dark else base.darker(106)
            else:
                bg = base
            fg = _contrast_foreground(bg)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintTextAndIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)

    variant_ = Property(str, variant, setVariant)


class FilledToolButton(_VariantToolButtonBase):
    """Solid filled tool button supporting semantic variants."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 6.0
        self._lightFill = QColor()
        self._darkFill = QColor()
        self.setFixedSize(34, 34)

    def variant(self) -> str:
        """Return semantic fill variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic fill variant."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def borderRadius(self) -> float:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setFillColor(self, light, dark):
        """Override base fill color for light/dark themes."""
        self._lightFill = QColor(light)
        self._darkFill = QColor(dark)
        self.update()

    def _effectiveFill(self) -> QColor:
        if self._lightFill.isValid() or self._darkFill.isValid():
            return autoFallbackThemeColor(self._lightFill, self._darkFill)
        return _resolve_semantic_accent(self._variant)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 36) if is_dark else QColor(0, 0, 0, 32)
            fg = QColor(255, 255, 255, 108) if is_dark else QColor(0, 0, 0, 100)
        else:
            base = self._effectiveFill()
            if self.isPressed or self.isDown():
                bg = base.darker(118)
            elif self.isHover:
                bg = base.lighter(110) if is_dark else base.darker(106)
            else:
                bg = base
            fg = _contrast_foreground(bg)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


# ======================================================================
# 3 & 4. OutlinedPushButton / OutlinedToolButton
# ======================================================================

class OutlinedPushButton(_VariantPushButtonBase):
    """Outlined push button suitable for secondary actions and toggleable filters."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 6.0
        self._lightColor = QColor()
        self._darkColor = QColor()
        self.setMinimumHeight(32)

    def variant(self) -> str:
        """Return semantic outline variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic outline variant."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def borderRadius(self) -> float:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setOutlineColor(self, light, dark):
        """Override outline and foreground color for light/dark themes."""
        self._lightColor = QColor(light)
        self._darkColor = QColor(dark)
        self.update()

    def _accent(self) -> QColor:
        if self._lightColor.isValid() or self._darkColor.isValid():
            return autoFallbackThemeColor(self._lightColor, self._darkColor)
        return _resolve_semantic_accent(self._variant)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)

        if not self.isEnabled():
            bg = Qt.BrushStyle.NoBrush
            border = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 38)
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            bw = 1.0
        else:
            accent = self._accent()
            if self.isChecked():
                bg = _with_alpha(accent, 52 if (self.isPressed or self.isDown()) else (38 if self.isHover else 28))
                border = accent
                bw = 1.4
                fg = accent
            elif self.isPressed or self.isDown():
                bg = _with_alpha(accent, 34)
                border = accent
                bw = 1.2
                fg = accent
            elif self.isHover:
                bg = _with_alpha(accent, 18)
                border = accent
                bw = 1.2
                fg = accent
            else:
                bg = Qt.BrushStyle.NoBrush
                border = _with_alpha(accent, 175)
                bw = 1.1
                fg = accent

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintTextAndIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


class OutlinedToolButton(_VariantToolButtonBase):
    """Outlined tool button with transparent fill and crisp themed border."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 6.0
        self._lightColor = QColor()
        self._darkColor = QColor()
        self.setFixedSize(34, 34)

    def variant(self) -> str:
        """Return semantic outline variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic outline variant."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def borderRadius(self) -> float:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setOutlineColor(self, light, dark):
        """Override outline and icon tint color."""
        self._lightColor = QColor(light)
        self._darkColor = QColor(dark)
        self.update()

    def _accent(self) -> QColor:
        if self._lightColor.isValid() or self._darkColor.isValid():
            return autoFallbackThemeColor(self._lightColor, self._darkColor)
        return _resolve_semantic_accent(self._variant)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)

        if not self.isEnabled():
            bg = Qt.BrushStyle.NoBrush
            border = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 38)
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            bw = 1.0
        else:
            accent = self._accent()
            if self.isChecked():
                bg = _with_alpha(accent, 42)
                border = accent
                bw = 1.4
            elif self.isPressed or self.isDown():
                bg = _with_alpha(accent, 34)
                border = accent
                bw = 1.2
            elif self.isHover:
                bg = _with_alpha(accent, 18)
                border = accent
                bw = 1.2
            else:
                bg = Qt.BrushStyle.NoBrush
                border = _with_alpha(accent, 175)
                bw = 1.1
            fg = accent

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


# ======================================================================
# 5 & 6. TextPushButton / TextToolButton
# ======================================================================

class TextPushButton(_VariantPushButtonBase):
    """Borderless text button with semantic color and subtle hover/pressed wash."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 5.0
        self.setMinimumHeight(32)

    def variant(self) -> str:
        """Return semantic text color variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic text color variant."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def borderRadius(self) -> float:
        """Return hover/pressed highlight corner radius."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set hover/pressed highlight corner radius."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if not self.isEnabled():
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            bg = None
        else:
            fg = _resolve_semantic_accent(self._variant)
            if self.isPressed or self.isDown():
                bg = _with_alpha(fg, 34)
            elif self.isHover:
                bg = _with_alpha(fg, 18)
            else:
                bg = None

        if bg is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintTextAndIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


class TextToolButton(_VariantToolButtonBase):
    """Borderless text-style tool button with semantic color tint."""

    def _postInit(self):
        self._variant = "accent"
        self._borderRadius = 5.0
        self.setFixedSize(34, 34)

    def variant(self) -> str:
        """Return semantic icon tint variant name."""
        return self._variant

    def setVariant(self, variant: str):
        """Set semantic icon tint variant."""
        self._variant = str(variant or "accent").strip().lower()
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if not self.isEnabled():
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            bg = None
        else:
            fg = _resolve_semantic_accent(self._variant)
            if self.isPressed or self.isDown():
                bg = _with_alpha(fg, 34)
            elif self.isHover:
                bg = _with_alpha(fg, 18)
            else:
                bg = None

        if bg is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


# ======================================================================
# 7 & 8. RoundPushButton / RoundToolButton
# ======================================================================

class RoundPushButton(_VariantPushButtonBase):
    """Rounded / pill-shaped push button with optional accent fill when checked or primary."""

    def _postInit(self):
        self._borderRadius: Optional[float] = None
        self._accent = False
        self.setMinimumHeight(34)

    def borderRadius(self) -> float:
        """Return effective corner radius in logical pixels."""
        if self._borderRadius is not None:
            return self._borderRadius
        return self.height() / 2.0

    def setBorderRadius(self, radius: Optional[float]):
        """Set explicit corner radius, or None for full pill rounding."""
        self._borderRadius = None if radius is None else max(0.0, float(radius))
        self.update()

    def isAccent(self) -> bool:
        """Return whether the button uses accent fill styling."""
        return self._accent

    def setAccent(self, accent: bool):
        """Toggle accent fill styling."""
        self._accent = bool(accent)
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        r = min(self.borderRadius(), rect.height() / 2.0)

        use_accent = self._accent or self.isChecked()
        if not self.isEnabled():
            bg = QColor(255, 255, 255, 26 if use_accent else 11) if is_dark else QColor(0, 0, 0, 26 if use_accent else 10)
            border = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 18)
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
        elif use_accent:
            base = themeColor()
            if self.isPressed or self.isDown():
                bg = ThemeColor.DARK_2.color() if is_dark else ThemeColor.LIGHT_2.color()
            elif self.isHover:
                bg = ThemeColor.DARK_1.color() if is_dark else ThemeColor.LIGHT_1.color()
            else:
                bg = base
            border = QColor(0, 0, 0, 0)
            fg = _contrast_foreground(bg)
        else:
            if self.isPressed or self.isDown():
                bg = QColor(255, 255, 255, 11) if is_dark else QColor(249, 249, 249, 150)
            elif self.isHover:
                bg = QColor(255, 255, 255, 22) if is_dark else QColor(249, 249, 249, 230)
            else:
                bg = QColor(255, 255, 255, 15) if is_dark else QColor(255, 255, 255, 195)
            border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 26)
            fg = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0) if border.alpha() > 0 else Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, r, r)

        self._paintTextAndIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, r)


class RoundToolButton(_VariantToolButtonBase):
    """Rounded / circular tool button with optional accent styling."""

    def _postInit(self):
        self._borderRadius: Optional[float] = None
        self._accent = False
        self.setMinimumSize(32, 32)
        self.resize(36, 36)

    def sizeHint(self) -> QSize:
        return QSize(36, 36)

    def borderRadius(self) -> float:
        """Return effective corner radius in logical pixels."""
        if self._borderRadius is not None:
            return self._borderRadius
        return min(self.width(), self.height()) / 2.0

    def setBorderRadius(self, radius: Optional[float]):
        """Set explicit corner radius, or None for full circle/pill."""
        self._borderRadius = None if radius is None else max(0.0, float(radius))
        self.update()

    def isAccent(self) -> bool:
        """Return whether the button uses accent fill styling."""
        return self._accent

    def setAccent(self, accent: bool):
        """Toggle accent fill styling."""
        self._accent = bool(accent)
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        r = min(self.borderRadius(), min(rect.width(), rect.height()) / 2.0)

        use_accent = self._accent or self.isChecked()
        if not self.isEnabled():
            bg = QColor(255, 255, 255, 26 if use_accent else 11) if is_dark else QColor(0, 0, 0, 26 if use_accent else 10)
            border = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 18)
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
        elif use_accent:
            bg = themeColor()
            if self.isPressed or self.isDown():
                bg = ThemeColor.DARK_2.color() if is_dark else ThemeColor.LIGHT_2.color()
            elif self.isHover:
                bg = ThemeColor.DARK_1.color() if is_dark else ThemeColor.LIGHT_1.color()
            border = QColor(0, 0, 0, 0)
            fg = _contrast_foreground(bg)
        else:
            if self.isPressed or self.isDown():
                bg = QColor(255, 255, 255, 11) if is_dark else QColor(249, 249, 249, 150)
            elif self.isHover:
                bg = QColor(255, 255, 255, 22) if is_dark else QColor(249, 249, 249, 230)
            else:
                bg = QColor(255, 255, 255, 15) if is_dark else QColor(255, 255, 255, 195)
            border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 26)
            fg = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0) if border.alpha() > 0 else Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, r, r)

        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, r)


# ======================================================================
# 9. TransparentCircleToolButton
# ======================================================================

class TransparentCircleToolButton(_VariantToolButtonBase):
    """Transparent circular tool button with circular hover/pressed overlay."""

    def _postInit(self):
        self.setFixedSize(36, 36)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        r = min(rect.width(), rect.height()) / 2.0

        if self.isEnabled() and (self.isHover or self.isPressed or self.isDown() or self.isChecked()):
            if self.isPressed or self.isDown():
                bg = QColor(255, 255, 255, 26) if is_dark else QColor(0, 0, 0, 24)
            elif self.isChecked():
                bg = _with_alpha(themeColor(), 36)
            else:
                bg = QColor(255, 255, 255, 16) if is_dark else QColor(0, 0, 0, 13)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawEllipse(rect)

        if not self.isEnabled():
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
        elif self.isChecked():
            fg = themeColor()
        else:
            fg = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)

        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, r, rect)


# ======================================================================
# 10. HyperlinkToolButton
# ======================================================================

class HyperlinkToolButton(_VariantToolButtonBase):
    """Tool button displaying a themed link icon that opens a URL when clicked."""

    @singledispatchmethod
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._url = QUrl()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(34, 34)
        self.clicked.connect(self._onClicked)

    @__init__.register
    def _(self, url: str, icon: Union[QIcon, str, FluentIconBase] = None, parent: Optional[QWidget] = None):
        self.__init__(parent=parent)
        self.setUrl(url)
        if icon is not None:
            self.setIcon(icon)

    @__init__.register
    def _(self, icon: FluentIconBase, url: str, parent: Optional[QWidget] = None):
        self.__init__(url, icon, parent)

    def getUrl(self) -> QUrl:
        """Return the target ``QUrl``."""
        return QUrl(self._url)

    def setUrl(self, url: Union[str, QUrl]):
        """Set the target URL opened when clicked."""
        self._url = QUrl(url)

    def _onClicked(self):
        if self._url.isValid():
            QDesktopServices.openUrl(self._url)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)

        if self.isEnabled() and (self.isHover or self.isPressed or self.isDown()):
            alpha = 32 if (self.isPressed or self.isDown()) else 18
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_with_alpha(themeColor(), alpha))
            painter.drawRoundedRect(rect, 5.0, 5.0)

        fg = themeColor() if self.isEnabled() else (QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92))
        self._paintCenteredIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, 5.0)

    url = Property(QUrl, getUrl, setUrl)


# ======================================================================
# 11. GlassPushButton
# ======================================================================

class GlassPushButton(_VariantPushButtonBase):
    """Translucent glass-effect push button with subtle specular highlight and crisp border."""

    def _postInit(self):
        self._borderRadius = 8.0
        self._tintColor = QColor()
        self.setMinimumHeight(34)

    def borderRadius(self) -> float:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setTintColor(self, color: Union[str, QColor, Qt.GlobalColor]):
        """Set optional translucent tint color blended into the glass surface."""
        self._tintColor = QColor(color)
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)

        if not self.isEnabled():
            base_top = QColor(255, 255, 255, 16) if is_dark else QColor(255, 255, 255, 70)
            base_bot = QColor(255, 255, 255, 8) if is_dark else QColor(240, 240, 240, 50)
            border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 22)
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
        else:
            tint = self._tintColor if self._tintColor.isValid() else QColor(255, 255, 255)
            if self.isPressed or self.isDown():
                a_top, a_bot = (28, 16) if is_dark else (120, 88)
                border = QColor(255, 255, 255, 65) if is_dark else QColor(255, 255, 255, 180)
            elif self.isHover:
                a_top, a_bot = (56, 26) if is_dark else (195, 140)
                border = QColor(255, 255, 255, 110) if is_dark else QColor(255, 255, 255, 230)
            else:
                a_top, a_bot = (42, 18) if is_dark else (165, 112)
                border = QColor(255, 255, 255, 78) if is_dark else QColor(0, 0, 0, 32)
            base_top = _with_alpha(tint, a_top)
            base_bot = _with_alpha(tint, a_bot)
            fg = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)

        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, base_top)
        grad.setColorAt(1.0, base_bot)

        painter.setBrush(grad)
        painter.setPen(QPen(border, 1.1))
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        # Specular top sheen line
        if self.isEnabled():
            sheen_pen = QPen(QColor(255, 255, 255, 90 if is_dark else 200), 1.0)
            painter.setPen(sheen_pen)
            inset = self._borderRadius
            painter.drawLine(
                QPointF(rect.left() + inset, rect.top() + 1.2),
                QPointF(rect.right() - inset, rect.top() + 1.2),
            )

        self._paintTextAndIcon(painter, fg)
        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, self._borderRadius)


# ======================================================================
# 12. LuminaPushButton
# ======================================================================

class LuminaPushButton(_VariantPushButtonBase):
    """Glowing luminous push button with soft gradient fill and outer halo."""

    def _postInit(self):
        self._borderRadius = 8.0
        self._lightStartColor = QColor()
        self._darkStartColor = QColor()
        self._lightEndColor = QColor()
        self._darkEndColor = QColor()
        self.setMinimumHeight(36)

    def borderRadius(self) -> float:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self.update()

    def setGlowColors(self, start_color, end_color):
        """Set explicit gradient start/end colors for the luminous button."""
        c1, c2 = QColor(start_color), QColor(end_color)
        self._lightStartColor = c1
        self._darkStartColor = c1
        self._lightEndColor = c2
        self._darkEndColor = c2
        self.update()

    def _gradientPair(self) -> Tuple[QColor, QColor]:
        if self._lightStartColor.isValid() and self._lightEndColor.isValid():
            return self._lightStartColor, self._lightEndColor
        base = themeColor()
        return base.lighter(122), base.darker(115)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        # Leave 2px margin for soft luminous outer halo
        rect = QRectF(self.rect()).adjusted(2.0, 2.0, -2.0, -2.0)

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 26)
            fg = QColor(255, 255, 255, 96) if is_dark else QColor(0, 0, 0, 96)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)
            self._paintTextAndIcon(painter, fg)
            return

        c1, c2 = self._gradientPair()
        # Outer luminous halo
        halo_alpha = 52 if (self.isPressed or self.isDown()) else (118 if self.isHover else 76)
        halo_rect = rect.adjusted(-1.5, -1.5, 1.5, 1.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_with_alpha(c1, halo_alpha), 3.0))
        painter.drawRoundedRect(halo_rect, self._borderRadius + 1.5, self._borderRadius + 1.5)

        if self.isPressed or self.isDown():
            c1, c2 = c1.darker(110), c2.darker(112)
        elif self.isHover:
            c1, c2 = c1.lighter(108), c2.lighter(106)

        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, c1)
        grad.setColorAt(1.0, c2)

        painter.setBrush(grad)
        painter.setPen(QPen(_with_alpha(QColor(255, 255, 255), 115), 1.0))
        painter.drawRoundedRect(rect, self._borderRadius, self._borderRadius)

        fg = _contrast_foreground(c2)
        self._paintTextAndIcon(painter, fg)
        if self.hasFocus():
            paint_focus_ring(painter, self, self._borderRadius, rect)
