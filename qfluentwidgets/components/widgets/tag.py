# coding:utf-8
"""Tag component supporting semantic variants, closable button, checkable state, and keyboard access."""
from enum import Enum
from typing import Optional, Tuple, Union

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIconBase
from ._m3_utils import blendColors, drawFocusRing, elideText, isQtValid, paintIcon


class TagVariant(Enum):
    """Semantic color variants for Tag."""

    NEUTRAL = "neutral"
    ACCENT = "accent"
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


_VARIANT_ALIASES = {
    "neutral": TagVariant.NEUTRAL,
    "default": TagVariant.NEUTRAL,
    "accent": TagVariant.ACCENT,
    "primary": TagVariant.ACCENT,
    "info": TagVariant.INFO,
    "success": TagVariant.SUCCESS,
    "warning": TagVariant.WARNING,
    "error": TagVariant.ERROR,
    "danger": TagVariant.ERROR,
}

_VARIANT_LABELS = {
    TagVariant.NEUTRAL: "标签",
    TagVariant.ACCENT: "强调",
    TagVariant.INFO: "信息",
    TagVariant.SUCCESS: "成功",
    TagVariant.WARNING: "警告",
    TagVariant.ERROR: "错误",
}


def _normalizeVariant(variant: Union[TagVariant, str]) -> TagVariant:
    if isinstance(variant, TagVariant):
        return variant
    if isinstance(variant, str):
        key = variant.strip().lower()
        if key in _VARIANT_ALIASES:
            return _VARIANT_ALIASES[key]
    raise ValueError(f"Unsupported TagVariant: {variant!r}")


class _TagCloseButton(QAbstractButton):
    """Keyboard-focusable close button embedded inside a closable Tag."""

    def __init__(self, tag: "Tag"):
        super().__init__(tag)
        self._tag = tag
        self._hovered = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("关闭")
        self.setAccessibleName("关闭标签")

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = QRectF(self.rect())
        if self.isEnabled() and (self.isDown() or self._hovered):
            bg_token = SemanticColor.BG_PRESSED if self.isDown() else SemanticColor.BG_HOVER
            painter.setPen(Qt.NoPen)
            painter.setBrush(semanticColor(bg_token, widget=self))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 3, 3)

        fg = self._tag._currentForegroundColor()
        if not self.isEnabled():
            fg = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)

        cx, cy = rect.center().x(), rect.center().y()
        arm = min(rect.width(), rect.height()) * 0.22
        pen = QPen(fg, 1.4, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx - arm, cy - arm), QPointF(cx + arm, cy + arm))
        painter.drawLine(QPointF(cx - arm, cy + arm), QPointF(cx + arm, cy - arm))

        if self.hasFocus() and self.isEnabled():
            drawFocusRing(painter, rect, 3.0, self)


class Tag(QWidget):
    """Fluent tag supporting semantic colors, closable button, and checkable/selected state."""

    closed = Signal()
    clicked = Signal()
    toggled = Signal(bool)

    def __init__(
        self,
        text: str = "",
        variant: Union[TagVariant, str] = TagVariant.NEUTRAL,
        parent: Optional[QWidget] = None,
        *,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        closable: bool = False,
        checkable: bool = False,
        checked: bool = False,
    ):
        super().__init__(parent=parent)
        self._text = "" if text is None else str(text)
        self._variant = _normalizeVariant(variant)
        self._icon = icon
        self._closable = bool(closable)
        self._checkable = bool(checkable)
        self._checked = bool(checked) if self._checkable else False
        self._hovered = False
        self._pressed = False
        self._isElided = False
        self._explicitAccessibleName: Optional[str] = None
        self._explicitToolTip: Optional[str] = None

        self.closeButton = _TagCloseButton(self)
        self.closeButton.clicked.connect(self._onCloseClicked)
        self.closeButton.setVisible(self._closable)

        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._syncFocusPolicy()

        designTokens.subscribe(self, self._onTokensChanged)
        self._applyMetrics()
        self._updateAccessibleNames()
        self._positionCloseButton()
        self._refreshToolTip()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def text(self) -> str:
        return self._text

    def setText(self, text: str):
        text = "" if text is None else str(text)
        if text == self._text:
            return
        self._text = text
        self._updateAccessibleNames()
        self.updateGeometry()
        self._positionCloseButton()
        self._refreshToolTip()
        self.update()

    def variant(self) -> TagVariant:
        return self._variant

    def setVariant(self, variant: Union[TagVariant, str]):
        v = _normalizeVariant(variant)
        if v == self._variant:
            return
        self._variant = v
        self._updateAccessibleNames()
        self.update()

    def icon(self):
        return self._icon

    def setIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        self._icon = icon
        self.updateGeometry()
        self._positionCloseButton()
        self._refreshToolTip()
        self.update()

    def isClosable(self) -> bool:
        return self._closable

    def setClosable(self, closable: bool):
        closable = bool(closable)
        if closable == self._closable:
            return
        self._closable = closable
        self.closeButton.setVisible(closable)
        self.closeButton.setEnabled(self.isEnabled() and closable)
        self.updateGeometry()
        self._positionCloseButton()
        self._refreshToolTip()
        self.update()

    def isCheckable(self) -> bool:
        return self._checkable

    def setCheckable(self, checkable: bool):
        checkable = bool(checkable)
        if checkable == self._checkable:
            return
        self._checkable = checkable
        if not checkable and self._checked:
            self._checked = False
            self.toggled.emit(False)
        self._syncFocusPolicy()
        self._updateAccessibleNames()
        self.updateGeometry()
        self._positionCloseButton()
        self._refreshToolTip()
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool):
        checked = bool(checked)
        if not self._checkable:
            if not checked:
                return
            self._checkable = True
            self._syncFocusPolicy()
        if checked == self._checked:
            return
        self._checked = checked
        self._updateAccessibleNames()
        self.updateGeometry()
        self._positionCloseButton()
        self._refreshToolTip()
        self.toggled.emit(checked)
        self.update()

    def isElided(self) -> bool:
        return self._isElided

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        if self._explicitAccessibleName is not None:
            super().setAccessibleName(self._explicitAccessibleName)
        else:
            self._updateAccessibleNames()

    def setToolTip(self, tip: str):
        self._explicitToolTip = tip if tip else None
        super().setToolTip(tip)

    # ------------------------------------------------------------------
    # Convenience factories
    # ------------------------------------------------------------------
    @classmethod
    def neutral(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.NEUTRAL, parent, **kwargs)

    @classmethod
    def accent(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.ACCENT, parent, **kwargs)

    @classmethod
    def info(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.INFO, parent, **kwargs)

    @classmethod
    def success(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.SUCCESS, parent, **kwargs)

    @classmethod
    def warning(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.WARNING, parent, **kwargs)

    @classmethod
    def error(cls, text: str = "", parent=None, **kwargs):
        return cls(text, TagVariant.ERROR, parent, **kwargs)

    # ------------------------------------------------------------------
    # Internal state & tokens
    # ------------------------------------------------------------------
    def _syncFocusPolicy(self):
        if self._checkable:
            self.setFocusPolicy(Qt.StrongFocus)
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setFocusPolicy(Qt.NoFocus)
            self.unsetCursor()

    def _onCloseClicked(self):
        if not self.isEnabled() or not self._closable:
            return
        self.closed.emit()

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._positionCloseButton()
        self._refreshToolTip()
        self.update()

    def _applyMetrics(self):
        font_size = designMetric("tagFontSize", self, 12)
        height = designMetric("tagHeight", self, 26)
        btn_size = designMetric("tagCloseButtonSize", self, 16)
        self.setFont(getFont(font_size))
        self.setFixedHeight(height)
        self.closeButton.setFixedSize(btn_size, btn_size)
        self.updateGeometry()

    def _updateAccessibleNames(self):
        if self._explicitAccessibleName is None:
            parts = []
            if self._variant != TagVariant.NEUTRAL:
                parts.append(_VARIANT_LABELS[self._variant])
            if self._text:
                parts.append(self._text)
            else:
                parts.append("标签")
            if self._checkable:
                parts.append("已选中" if self._checked else "未选中")
            super().setAccessibleName("，".join(parts))

        close_name = f"关闭 {self._text}" if self._text else "关闭标签"
        self.closeButton.setAccessibleName(close_name)

    def _resolveColors(self) -> Tuple[QColor, QColor, QColor]:
        if not self.isEnabled():
            return (
                semanticColor(SemanticColor.TEXT_DISABLED, widget=self),
                semanticColor(SemanticColor.BG_DISABLED, widget=self),
                semanticColor(SemanticColor.BORDER_DISABLED, widget=self),
            )

        if self._checkable and self._checked:
            fg = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
            bg = semanticColor(SemanticColor.ACCENT, widget=self)
            if self._pressed:
                bg = semanticColor(SemanticColor.ACCENT_PRESSED, widget=self)
            elif self._hovered:
                bg = semanticColor(SemanticColor.ACCENT_HOVER, widget=self)
            return fg, bg, bg

        if self._variant == TagVariant.ACCENT:
            accent = semanticColor(SemanticColor.ACCENT, widget=self)
            surface = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            fg = accent
            bg = blendColors(surface, accent, 0.14)
            border = blendColors(surface, accent, 0.38)
        elif self._variant == TagVariant.SUCCESS:
            fg = semanticColor(SemanticColor.SUCCESS, widget=self)
            bg = semanticColor(SemanticColor.SUCCESS_BG, widget=self)
            border = blendColors(bg, fg, 0.28)
        elif self._variant == TagVariant.WARNING:
            fg = semanticColor(SemanticColor.WARNING, widget=self)
            bg = semanticColor(SemanticColor.WARNING_BG, widget=self)
            border = blendColors(bg, fg, 0.28)
        elif self._variant == TagVariant.ERROR:
            fg = semanticColor(SemanticColor.ERROR, widget=self)
            bg = semanticColor(SemanticColor.ERROR_BG, widget=self)
            border = blendColors(bg, fg, 0.28)
        elif self._variant == TagVariant.INFO:
            fg = semanticColor(SemanticColor.INFO, widget=self)
            bg = semanticColor(SemanticColor.INFO_BG, widget=self)
            border = blendColors(bg, fg, 0.28)
        else:
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
            bg = semanticColor(SemanticColor.BG_ALT, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)

        if self._checkable and (self._pressed or self._hovered):
            overlay = semanticColor(
                SemanticColor.BG_PRESSED if self._pressed else SemanticColor.BG_HOVER,
                widget=self,
            )
            bg = blendColors(bg, overlay, 0.55)

        return fg, bg, border

    def _currentForegroundColor(self) -> QColor:
        return self._resolveColors()[0]

    def _leadingWidth(self) -> int:
        gap = designMetric("tagGap", self, 6)
        icon_size = designMetric("tagIconSize", self, 14)
        extra = 0
        if self._checkable and self._checked:
            extra += icon_size
            if self._text or self._icon is not None:
                extra += gap
        if self._icon is not None:
            extra += icon_size
            if self._text:
                extra += gap
        return extra

    def _trailingWidth(self) -> int:
        if not self._closable:
            return 0
        gap = designMetric("tagGap", self, 6)
        btn_size = designMetric("tagCloseButtonSize", self, 16)
        return btn_size + (gap if (self._text or self._icon is not None or self._checked) else 0)

    def _positionCloseButton(self):
        if not self._closable:
            return
        pad_x = designMetric("tagPaddingX", self, 10)
        btn_size = designMetric("tagCloseButtonSize", self, 16)
        x = max(2, self.width() - max(4, pad_x // 2) - btn_size)
        y = (self.height() - btn_size) // 2
        self.closeButton.move(x, y)

    def _availableTextWidth(self) -> int:
        pad_x = designMetric("tagPaddingX", self, 10)
        right_pad = max(4, pad_x // 2) if self._closable else pad_x
        return max(0, self.width() - pad_x - right_pad - self._leadingWidth() - self._trailingWidth())

    def _refreshToolTip(self):
        if not self._text or self.width() <= 0:
            self._isElided = False
            if self._explicitToolTip is None:
                super().setToolTip("")
            return
        _disp, elided = elideText(self, self._text, self._availableTextWidth(), Qt.ElideRight)
        self._isElided = elided
        if self._explicitToolTip is None:
            super().setToolTip(self._text if elided else "")

    def minimumSizeHint(self) -> QSize:
        pad_x = designMetric("tagPaddingX", self, 10)
        right_pad = max(4, pad_x // 2) if self._closable else pad_x
        h = designMetric("tagHeight", self, 26)
        min_text = self.fontMetrics().horizontalAdvance("...") if self._text else 0
        return QSize(max(h, pad_x + right_pad + self._leadingWidth() + self._trailingWidth() + min_text), h)

    def sizeHint(self) -> QSize:
        pad_x = designMetric("tagPaddingX", self, 10)
        right_pad = max(4, pad_x // 2) if self._closable else pad_x
        h = designMetric("tagHeight", self, 26)
        text_w = self.fontMetrics().horizontalAdvance(self._text) if self._text else 0
        w = max(h, pad_x + right_pad + self._leadingWidth() + self._trailingWidth() + text_w)
        return QSize(w, h)

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange and hasattr(self, "closeButton"):
            self.closeButton.setEnabled(self.isEnabled() and self._closable)
            self.update()
        elif event.type() == QEvent.ParentChange and hasattr(self, "closeButton"):
            self._onTokensChanged()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._positionCloseButton()
        self._refreshToolTip()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled() and self._checkable:
            self._pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._pressed:
            self._pressed = False
            if self.isEnabled() and self._checkable and self.rect().contains(event.position().toPoint()):
                self.setChecked(not self._checked)
                self.clicked.emit()
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if self._checkable and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.setChecked(not self._checked)
            self.clicked.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        fg, bg, border = self._resolveColors()
        radius = float(designMetric("controlRadius", self, 4))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        pad_x = designMetric("tagPaddingX", self, 10)
        gap = designMetric("tagGap", self, 6)
        icon_size = float(designMetric("tagIconSize", self, 14))
        x = float(pad_x)
        cy = self.height() / 2.0

        # Non-color-only selected indicator (check mark)
        if self._checkable and self._checked:
            pen = QPen(fg, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            cx = x + icon_size / 2.0
            p1 = QPointF(cx - icon_size * 0.28, cy + icon_size * 0.02)
            p2 = QPointF(cx - icon_size * 0.06, cy + icon_size * 0.24)
            p3 = QPointF(cx + icon_size * 0.30, cy - icon_size * 0.20)
            painter.drawPolyline([p1, p2, p3])
            x += icon_size + (gap if (self._text or self._icon is not None) else 0)

        if self._icon is not None:
            icon_rect = QRectF(x, cy - icon_size / 2.0, icon_size, icon_size)
            paintIcon(self._icon, painter, icon_rect, color=fg, enabled=self.isEnabled())
            x += icon_size + (gap if self._text else 0)

        if self._text:
            right_pad = max(4, pad_x // 2) if self._closable else pad_x
            avail = max(0, int(self.width() - right_pad - self._trailingWidth() - x))
            display, elided = elideText(self, self._text, avail, Qt.ElideRight)
            if elided != self._isElided:
                self._isElided = elided
                if self._explicitToolTip is None:
                    super().setToolTip(self._text if elided else "")
            painter.setFont(self.font())
            painter.setPen(fg)
            painter.drawText(QRectF(x, 0, avail, self.height()), Qt.AlignVCenter | Qt.AlignLeft, display)

        if self._checkable and self.hasFocus() and self.isEnabled():
            drawFocusRing(painter, QRectF(self.rect()), radius, self)
