# coding:utf-8
"""StatusBadge component displaying semantic status with text and optional dot/icon."""
from enum import Enum
from typing import Optional, Tuple, Union

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIconBase
from ._m3_utils import blendColors, elideText, isQtValid, paintIcon


class StatusLevel(Enum):
    """Semantic status levels for StatusBadge."""

    NEUTRAL = "neutral"
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


_LEVEL_ALIASES = {
    "neutral": StatusLevel.NEUTRAL,
    "default": StatusLevel.NEUTRAL,
    "info": StatusLevel.INFO,
    "information": StatusLevel.INFO,
    "success": StatusLevel.SUCCESS,
    "ok": StatusLevel.SUCCESS,
    "warning": StatusLevel.WARNING,
    "caution": StatusLevel.WARNING,
    "error": StatusLevel.ERROR,
    "danger": StatusLevel.ERROR,
    "critical": StatusLevel.ERROR,
}

_LEVEL_LABELS = {
    StatusLevel.NEUTRAL: "默认",
    StatusLevel.INFO: "信息",
    StatusLevel.SUCCESS: "成功",
    StatusLevel.WARNING: "警告",
    StatusLevel.ERROR: "错误",
}


def _normalizeLevel(level: Union[StatusLevel, str]) -> StatusLevel:
    if isinstance(level, StatusLevel):
        return level
    if isinstance(level, str):
        key = level.strip().lower()
        if key in _LEVEL_ALIASES:
            return _LEVEL_ALIASES[key]
    raise ValueError(f"Unsupported StatusLevel: {level!r}")


class StatusBadge(QWidget):
    """Semantic status pill badge combining text, optional dot/icon, and accessible name.

    Status is never conveyed by color alone: the badge keeps textual content or
    semantic status name in its accessibleName.
    """

    def __init__(
        self,
        text: str = "",
        level: Union[StatusLevel, str] = StatusLevel.NEUTRAL,
        parent: Optional[QWidget] = None,
        *,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        showDot: bool = False,
    ):
        super().__init__(parent=parent)
        self._text = "" if text is None else str(text)
        self._level = _normalizeLevel(level)
        self._icon = icon
        self._showDot = bool(showDot)
        self._customFg: Optional[Tuple[Optional[QColor], Optional[QColor]]] = None
        self._customBg: Optional[Tuple[Optional[QColor], Optional[QColor]]] = None
        self._explicitAccessibleName: Optional[str] = None
        self._explicitToolTip: Optional[str] = None
        self._isElided = False

        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)

        designTokens.subscribe(self, self._onTokensChanged)
        self._applyMetrics()
        self._updateAccessibleName()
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
        self._updateAccessibleName()
        self.updateGeometry()
        self._refreshToolTip()
        self.update()

    def level(self) -> StatusLevel:
        return self._level

    def setLevel(self, level: Union[StatusLevel, str]):
        lvl = _normalizeLevel(level)
        if lvl == self._level:
            return
        self._level = lvl
        self._updateAccessibleName()
        self.update()

    def icon(self):
        return self._icon

    def setIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        self._icon = icon
        self.updateGeometry()
        self._refreshToolTip()
        self.update()

    def isDotVisible(self) -> bool:
        return self._showDot

    def setDotVisible(self, visible: bool):
        visible = bool(visible)
        if visible == self._showDot:
            return
        self._showDot = visible
        self.updateGeometry()
        self._refreshToolTip()
        self.update()

    def setCustomColor(self, fgLight=None, fgDark=None, bgLight=None, bgDark=None):
        """Override foreground/background colors in light/dark themes."""
        if fgLight is None and fgDark is None:
            self._customFg = None
        else:
            self._customFg = (
                QColor(fgLight) if fgLight is not None else None,
                QColor(fgDark) if fgDark is not None else None,
            )
        if bgLight is None and bgDark is None:
            self._customBg = None
        else:
            self._customBg = (
                QColor(bgLight) if bgLight is not None else None,
                QColor(bgDark) if bgDark is not None else None,
            )
        self.update()

    def clearCustomColor(self):
        self._customFg = None
        self._customBg = None
        self.update()

    def isElided(self) -> bool:
        return self._isElided

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        if self._explicitAccessibleName is not None:
            super().setAccessibleName(self._explicitAccessibleName)
        else:
            self._updateAccessibleName()

    def setToolTip(self, tip: str):
        self._explicitToolTip = tip if tip else None
        super().setToolTip(tip)

    # ------------------------------------------------------------------
    # Convenience factories
    # ------------------------------------------------------------------
    @classmethod
    def success(cls, text: str = "", parent=None, *, icon=None, showDot: bool = True):
        return cls(text, StatusLevel.SUCCESS, parent, icon=icon, showDot=showDot)

    @classmethod
    def warning(cls, text: str = "", parent=None, *, icon=None, showDot: bool = True):
        return cls(text, StatusLevel.WARNING, parent, icon=icon, showDot=showDot)

    @classmethod
    def error(cls, text: str = "", parent=None, *, icon=None, showDot: bool = True):
        return cls(text, StatusLevel.ERROR, parent, icon=icon, showDot=showDot)

    @classmethod
    def info(cls, text: str = "", parent=None, *, icon=None, showDot: bool = True):
        return cls(text, StatusLevel.INFO, parent, icon=icon, showDot=showDot)

    @classmethod
    def neutral(cls, text: str = "", parent=None, *, icon=None, showDot: bool = False):
        return cls(text, StatusLevel.NEUTRAL, parent, icon=icon, showDot=showDot)

    # ------------------------------------------------------------------
    # Design token sync
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._refreshToolTip()
        self.update()

    def _applyMetrics(self):
        font_size = designMetric("badgeFontSize", self, 12)
        height = designMetric("badgeHeight", self, 24)
        self.setFont(getFont(font_size))
        self.setFixedHeight(height)
        self.updateGeometry()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName is not None:
            return
        label = _LEVEL_LABELS[self._level]
        if self._text:
            super().setAccessibleName(f"{label}：{self._text}")
        else:
            super().setAccessibleName(label)

    def _resolveColors(self) -> Tuple[QColor, QColor, QColor]:
        """Return (foreground, background, border) semantic colors."""
        if not self.isEnabled():
            return (
                semanticColor(SemanticColor.TEXT_DISABLED, widget=self),
                semanticColor(SemanticColor.BG_DISABLED, widget=self),
                semanticColor(SemanticColor.BORDER_DISABLED, widget=self),
            )

        from ...common.config import isDarkThemeMode
        dark = isDarkThemeMode()
        idx = 1 if dark else 0

        if self._level == StatusLevel.SUCCESS:
            fg = semanticColor(SemanticColor.SUCCESS, widget=self)
            bg = semanticColor(SemanticColor.SUCCESS_BG, widget=self)
        elif self._level == StatusLevel.WARNING:
            fg = semanticColor(SemanticColor.WARNING, widget=self)
            bg = semanticColor(SemanticColor.WARNING_BG, widget=self)
        elif self._level == StatusLevel.ERROR:
            fg = semanticColor(SemanticColor.ERROR, widget=self)
            bg = semanticColor(SemanticColor.ERROR_BG, widget=self)
        elif self._level == StatusLevel.INFO:
            fg = semanticColor(SemanticColor.INFO, widget=self)
            bg = semanticColor(SemanticColor.INFO_BG, widget=self)
        else:
            fg = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
            bg = semanticColor(SemanticColor.BG_ALT, widget=self)

        if self._customFg is not None and self._customFg[idx] is not None:
            fg = QColor(self._customFg[idx])
        if self._customBg is not None and self._customBg[idx] is not None:
            bg = QColor(self._customBg[idx])

        border = (
            semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
            if self._level == StatusLevel.NEUTRAL
            else blendColors(bg, fg, 0.25)
        )
        return fg, bg, border

    def _leadingWidth(self) -> int:
        gap = designMetric("badgeGap", self, 5)
        icon_size = designMetric("badgeIconSize", self, 14)
        dot_size = designMetric("badgeDotSize", self, 6)
        extra = 0
        if self._icon is not None:
            extra += icon_size
            if self._text:
                extra += gap
        elif self._showDot:
            extra += dot_size
            if self._text:
                extra += gap
        return extra

    def _availableTextWidth(self) -> int:
        pad_x = designMetric("badgePaddingX", self, 8)
        return max(0, self.width() - pad_x * 2 - self._leadingWidth())

    def _refreshToolTip(self):
        if not self._text:
            self._isElided = False
            if self._explicitToolTip is None:
                super().setToolTip("")
            return
        avail = self._availableTextWidth()
        if self.width() <= 0:
            self._isElided = False
            if self._explicitToolTip is None:
                super().setToolTip("")
            return
        _disp, elided = elideText(self, self._text, avail, Qt.ElideRight)
        self._isElided = elided
        if self._explicitToolTip is None:
            super().setToolTip(self._text if elided else "")

    def minimumSizeHint(self) -> QSize:
        pad_x = designMetric("badgePaddingX", self, 8)
        h = designMetric("badgeHeight", self, 24)
        min_text = self.fontMetrics().horizontalAdvance("...") if self._text else 0
        return QSize(max(h, pad_x * 2 + self._leadingWidth() + min_text), h)

    def sizeHint(self) -> QSize:
        pad_x = designMetric("badgePaddingX", self, 8)
        h = designMetric("badgeHeight", self, 24)
        text_w = self.fontMetrics().horizontalAdvance(self._text) if self._text else 0
        w = max(h, pad_x * 2 + self._leadingWidth() + text_w)
        return QSize(w, h)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, "_level"):
            self._onTokensChanged()
        elif event.type() == QEvent.EnabledChange and hasattr(self, "_level"):
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refreshToolTip()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        fg, bg, border = self._resolveColors()
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2.0

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        pad_x = designMetric("badgePaddingX", self, 8)
        gap = designMetric("badgeGap", self, 5)
        x = float(pad_x)
        cy = self.height() / 2.0

        if self._icon is not None:
            icon_size = float(designMetric("badgeIconSize", self, 14))
            icon_rect = QRectF(x, cy - icon_size / 2.0, icon_size, icon_size)
            paintIcon(self._icon, painter, icon_rect, color=fg, enabled=self.isEnabled())
            x += icon_size + (gap if self._text else 0)
        elif self._showDot:
            dot_size = float(designMetric("badgeDotSize", self, 6))
            dot_rect = QRectF(x, cy - dot_size / 2.0, dot_size, dot_size)
            painter.setPen(Qt.NoPen)
            painter.setBrush(fg)
            painter.drawEllipse(dot_rect)
            x += dot_size + (gap if self._text else 0)

        if self._text:
            avail = max(0, int(self.width() - pad_x - x))
            display, elided = elideText(self, self._text, avail, Qt.ElideRight)
            if elided != self._isElided:
                self._isElided = elided
                if self._explicitToolTip is None:
                    super().setToolTip(self._text if elided else "")
            painter.setFont(self.font())
            painter.setPen(fg)
            text_rect = QRectF(x, 0, avail, self.height())
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, display)
