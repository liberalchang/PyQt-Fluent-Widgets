# coding:utf-8
"""Fluent timeline card and timeline container widgets."""
from typing import List, Optional, Union

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.icon import FluentIconBase
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import blendColors, drawFocusRing, paintIcon
from .label import BodyLabel, CaptionLabel, StrongBodyLabel

IconLike = Union[QIcon, FluentIconBase, str, None]

_STATUS_COLOR_MAP = {
    "default": SemanticColor.BORDER_STRONG,
    "accent": SemanticColor.ACCENT,
    "success": SemanticColor.SUCCESS,
    "warning": SemanticColor.WARNING,
    "error": SemanticColor.ERROR,
    "info": SemanticColor.INFO,
}


class TimeLineCard(QFrame):
    """Fluent card representing a single node/event inside a TimeLineWidget or standalone."""

    clicked = Signal()

    def __init__(
        self,
        title: str = "",
        description: str = "",
        timestamp: str = "",
        parent: Optional[QWidget] = None,
        *,
        icon: IconLike = None,
        status: str = "default",
        dot_size: int = 12,
        content_widget: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._title = str(title)
        self._description = str(description)
        self._timestamp = str(timestamp)
        self._icon = icon
        self._status = str(status).strip().lower() if status else "default"
        self._statusColor: Optional[QColor] = None
        self._dotSize = max(8, int(dot_size))
        self._hovered = False
        self._contentWidget: Optional[QWidget] = None

        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)

        self._bodyLayout = QVBoxLayout(self)
        self._bodyLayout.setContentsMargins(14, 10, 14, 10)
        self._bodyLayout.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self.titleLabel = StrongBodyLabel(self._title, self)
        self.timestampLabel = CaptionLabel(self._timestamp, self)
        self.timestampLabel.setVisible(bool(self._timestamp))
        header.addWidget(self.titleLabel, 1)
        header.addWidget(self.timestampLabel, 0, Qt.AlignRight | Qt.AlignVCenter)
        self._bodyLayout.addLayout(header)

        self.descriptionLabel = BodyLabel(self._description, self)
        self.descriptionLabel.setWordWrap(True)
        self.descriptionLabel.setVisible(bool(self._description))
        self._bodyLayout.addWidget(self.descriptionLabel)

        if content_widget is not None:
            self.setContentWidget(content_widget)

        subscribe_material_surface(self, self.update)

    # --- Public API ---

    def title(self) -> str:
        """Return card title text."""
        return self._title

    def setTitle(self, title: str):
        """Set card title text."""
        self._title = str(title)
        self.titleLabel.setText(self._title)

    def description(self) -> str:
        """Return card description text."""
        return self._description

    def setDescription(self, description: str):
        """Set card description text."""
        self._description = str(description)
        self.descriptionLabel.setText(self._description)
        self.descriptionLabel.setVisible(bool(self._description))

    def timestamp(self) -> str:
        """Return timestamp string."""
        return self._timestamp

    def setTimestamp(self, timestamp: str):
        """Set timestamp string."""
        self._timestamp = str(timestamp)
        self.timestampLabel.setText(self._timestamp)
        self.timestampLabel.setVisible(bool(self._timestamp))

    def icon(self) -> IconLike:
        """Return indicator icon, if any."""
        return self._icon

    def setIcon(self, icon: IconLike):
        """Set optional indicator icon."""
        self._icon = icon
        self.update()

    def status(self) -> str:
        """Return semantic status key (`default`, `accent`, `success`, `warning`, `error`, `info`)."""
        return self._status

    def setStatus(self, status: str):
        """Set semantic status key."""
        self._status = str(status).strip().lower() if status else "default"
        self.update()

    def indicatorColor(self) -> QColor:
        """Resolve the effective indicator dot color for the current status/theme."""
        if self._statusColor is not None and self._statusColor.isValid():
            return QColor(self._statusColor)
        token = _STATUS_COLOR_MAP.get(self._status, SemanticColor.ACCENT)
        return semanticColor(token, widget=self)

    def setIndicatorColor(self, color: Optional[QColor]):
        """Override indicator color (None restores semantic status color)."""
        self._statusColor = QColor(color) if (color is not None and QColor(color).isValid()) else None
        self.update()

    def dotSize(self) -> int:
        """Return indicator dot diameter in logical pixels."""
        return self._dotSize

    def setDotSize(self, size: int):
        """Set indicator dot diameter in logical pixels."""
        self._dotSize = max(8, int(size))
        self.update()

    def setContentWidget(self, widget: Optional[QWidget]):
        """Attach or replace an optional custom body widget inside the card."""
        if self._contentWidget is not None:
            self._bodyLayout.removeWidget(self._contentWidget)
            self._contentWidget.setParent(None)
            self._contentWidget = None
        if widget is not None:
            self._contentWidget = widget
            self._bodyLayout.addWidget(widget)

    def contentWidget(self) -> Optional[QWidget]:
        """Return the attached custom content widget, if any."""
        return self._contentWidget

    # --- Events & Painting ---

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
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        surface = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        if self._hovered and enabled:
            hover = semanticColor(SemanticColor.BG_HOVER, widget=self)
            bg = blendColors(surface, hover, 0.45) if hover.alpha() < 255 else hover
            border = semanticColor(SemanticColor.BORDER_STRONG, widget=self)
        else:
            bg = surface
            border = semanticColor(
                SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
                widget=self,
            )

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class TimeLineWidget(QWidget):
    """Fluent vertical timeline container connecting TimeLineCard items with indicator nodes."""

    itemClicked = Signal(int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        item_spacing: int = 12,
        indicator_side: str = "left",
        reverse_order: bool = False,
    ):
        super().__init__(parent)
        self._cards: List[TimeLineCard] = []
        self._itemSpacing = max(4, int(item_spacing))
        self._indicatorSide = "left"
        self._reverseOrder = bool(reverse_order)
        self._lineWidth = 2.0
        self._lineColor: Optional[QColor] = None
        self._gutterWidth = 32

        self._layout = QVBoxLayout(self)
        self._layout.setSpacing(self._itemSpacing)
        self.setIndicatorSide(indicator_side)
        subscribe_material_surface(self, self.update)

    # --- Configuration API ---

    def itemSpacing(self) -> int:
        """Return vertical spacing between timeline cards."""
        return self._itemSpacing

    def setItemSpacing(self, spacing: int):
        """Set vertical spacing between timeline cards."""
        self._itemSpacing = max(4, int(spacing))
        self._layout.setSpacing(self._itemSpacing)
        self.update()

    def indicatorSide(self) -> str:
        """Return side where indicator dots/line appear (`'left'` or `'right'`)."""
        return self._indicatorSide

    def setIndicatorSide(self, side: str):
        """Set side where indicator dots/line appear (`'left'` or `'right'`)."""
        s = str(side).strip().lower()
        if s not in ("left", "right"):
            raise ValueError(f"Unsupported indicator side: {side!r}")
        self._indicatorSide = s
        if s == "left":
            self._layout.setContentsMargins(self._gutterWidth + 8, 8, 8, 8)
        else:
            self._layout.setContentsMargins(8, 8, self._gutterWidth + 8, 8)
        self.update()

    def isReverseOrder(self) -> bool:
        """Return whether cards are rendered in reverse order (newest first)."""
        return self._reverseOrder

    def setReverseOrder(self, reverse: bool):
        """Toggle reverse display order without mutating logical insertion indices."""
        rev = bool(reverse)
        if rev != self._reverseOrder:
            self._reverseOrder = rev
            self._rebuildLayout()

    def lineWidth(self) -> float:
        """Return connector line stroke width in logical pixels."""
        return self._lineWidth

    def setLineWidth(self, width: float):
        """Set connector line stroke width in logical pixels."""
        self._lineWidth = max(1.0, float(width))
        self.update()

    def setLineColor(self, color: Optional[QColor]):
        """Set explicit connector line color (None uses theme default border)."""
        self._lineColor = QColor(color) if (color is not None and QColor(color).isValid()) else None
        self.update()

    # --- Item management API ---

    def count(self) -> int:
        """Return number of timeline cards."""
        return len(self._cards)

    def cards(self) -> List[TimeLineCard]:
        """Return a shallow list of timeline cards in logical insertion order."""
        return list(self._cards)

    def cardAt(self, index: int) -> Optional[TimeLineCard]:
        """Return the card at logical `index`, or None if out of range."""
        if 0 <= index < len(self._cards):
            return self._cards[index]
        return None

    def addItem(
        self,
        title: str,
        description: str = "",
        timestamp: str = "",
        *,
        icon: IconLike = None,
        status: str = "default",
        content_widget: Optional[QWidget] = None,
    ) -> TimeLineCard:
        """Create and append a new TimeLineCard."""
        card = TimeLineCard(
            title=title,
            description=description,
            timestamp=timestamp,
            parent=self,
            icon=icon,
            status=status,
            content_widget=content_widget,
        )
        return self.addCard(card)

    def addCard(self, card: TimeLineCard) -> TimeLineCard:
        """Append an existing TimeLineCard instance."""
        return self.insertCard(len(self._cards), card)

    def insertItem(
        self,
        index: int,
        title: str,
        description: str = "",
        timestamp: str = "",
        *,
        icon: IconLike = None,
        status: str = "default",
        content_widget: Optional[QWidget] = None,
    ) -> TimeLineCard:
        """Create and insert a TimeLineCard at logical `index`."""
        card = TimeLineCard(
            title=title,
            description=description,
            timestamp=timestamp,
            parent=self,
            icon=icon,
            status=status,
            content_widget=content_widget,
        )
        return self.insertCard(index, card)

    def insertCard(self, index: int, card: TimeLineCard) -> TimeLineCard:
        """Insert an existing TimeLineCard at logical `index`."""
        idx = max(0, min(index, len(self._cards)))
        card.setParent(self)
        card.clicked.connect(lambda c=card: self._emitCardClicked(c))
        self._cards.insert(idx, card)
        self._rebuildLayout()
        return card

    def removeItem(self, index: int) -> Optional[TimeLineCard]:
        """Remove and return the TimeLineCard at logical `index`."""
        if not (0 <= index < len(self._cards)):
            return None
        card = self._cards.pop(index)
        self._layout.removeWidget(card)
        card.setParent(None)
        self._rebuildLayout()
        return card

    def clear(self):
        """Remove and delete all timeline cards."""
        while self._cards:
            card = self._cards.pop()
            self._layout.removeWidget(card)
            card.setParent(None)
            card.deleteLater()
        self._rebuildLayout()

    def _emitCardClicked(self, card: TimeLineCard):
        if card in self._cards:
            self.itemClicked.emit(self._cards.index(card))

    def _orderedCards(self) -> List[TimeLineCard]:
        return list(reversed(self._cards)) if self._reverseOrder else list(self._cards)

    def _rebuildLayout(self):
        while self._layout.count():
            self._layout.takeAt(0)
        for card in self._orderedCards():
            self._layout.addWidget(card)
        self._layout.addStretch(1)
        self.update()

    # --- Painting connector line & indicator nodes ---

    def _indicatorX(self) -> float:
        if self._indicatorSide == "left":
            return 8.0 + self._gutterWidth / 2.0
        return self.width() - 8.0 - self._gutterWidth / 2.0

    def paintEvent(self, event):
        super().paintEvent(event)
        ordered = [c for c in self._orderedCards() if not c.isHidden()]
        if not ordered:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        enabled = self.isEnabled()

        ix = self._indicatorX()
        centers = [QPointF(ix, c.geometry().top() + min(22.0, c.geometry().height() / 2.0)) for c in ordered]

        # Continuous vertical connector line between first and last node centers
        if len(centers) >= 2:
            line_color = QColor(self._lineColor) if self._lineColor is not None else semanticColor(
                SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
                widget=self,
            )
            painter.setPen(QPen(line_color, self._lineWidth))
            painter.drawLine(centers[0], centers[-1])

        bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        for card, center in zip(ordered, centers):
            dot_color = card.indicatorColor()
            if not (enabled and card.isEnabled()):
                dot_color.setAlpha(120)
            icon = card.icon()
            d = float(card.dotSize())
            if icon is not None:
                badge_r = max(d, 18.0) / 2.0
                badge_rect = QRectF(center.x() - badge_r, center.y() - badge_r, badge_r * 2, badge_r * 2)
                painter.setPen(QPen(dot_color, 1.5))
                painter.setBrush(bg)
                painter.drawEllipse(badge_rect)
                icon_s = badge_r * 1.15
                paintIcon(
                    icon,
                    painter,
                    QRectF(center.x() - icon_s / 2, center.y() - icon_s / 2, icon_s, icon_s),
                    color=dot_color,
                    enabled=enabled and card.isEnabled(),
                )
            else:
                r = d / 2.0
                painter.setPen(QPen(bg, 2.0))
                painter.setBrush(dot_color)
                painter.drawEllipse(QRectF(center.x() - r, center.y() - r, d, d))
