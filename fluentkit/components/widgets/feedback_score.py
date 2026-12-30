# coding:utf-8
"""Star rating widgets: StarWidget, SingleScoreWidget, and MultiScoreWidget."""

import math
from typing import Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Property, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ...common.font import setFont
from ...common.material_surface import paint_focus_ring, subscribe_material_surface
from ...common.style_sheet import isDarkTheme
from .label import BodyLabel


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _buildStarPath(rect: QRectF, points: int = 5, innerRatio: float = 0.44) -> QPainterPath:
    cx, cy = rect.center().x(), rect.center().y()
    outerR = min(rect.width(), rect.height()) / 2.0 - 1.0
    innerR = outerR * innerRatio
    path = QPainterPath()
    total = points * 2
    for i in range(total):
        angle = math.radians(-90.0 + i * (360.0 / total))
        r = outerR if i % 2 == 0 else innerR
        pt = QPointF(cx + r * math.cos(angle), cy + r * math.sin(angle))
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


class StarWidget(QWidget):
    """Single star icon supporting fractional fill ratio in [0.0, 1.0]."""

    clicked = Signal()

    def __init__(self, fillRatio: float = 1.0, size: int = 24,
                 parent: Optional[QWidget] = None, interactive: bool = False):
        """Initialize a StarWidget.

        Parameters
        ----------
        fillRatio: float
            Fill proportion between 0.0 (empty) and 1.0 (filled).
        size: int
            Logical square side length in pixels.
        parent: QWidget, optional
            Parent widget.
        interactive: bool
            Whether clicking emits ``clicked``.
        """
        super().__init__(parent)
        self._fillRatio = _clamp(float(fillRatio), 0.0, 1.0)
        self._starSize = max(10, int(size))
        self._interactive = bool(interactive)
        self._activeColor = QColor()
        self._inactiveColor = QColor()
        self._hovered = False

        self.setFixedSize(self._starSize, self._starSize)
        if self._interactive:
            self.setCursor(Qt.PointingHandCursor)
            self.setFocusPolicy(Qt.StrongFocus)
        subscribe_material_surface(self, self.update)

    def fillRatio(self) -> float:
        """Return star fill ratio in [0.0, 1.0]."""
        return self._fillRatio

    def setFillRatio(self, ratio: float):
        """Set star fill ratio clamped to [0.0, 1.0]."""
        r = _clamp(float(ratio), 0.0, 1.0)
        if r != self._fillRatio:
            self._fillRatio = r
            self.update()

    fillRatioProp = Property(float, fillRatio, setFillRatio)

    def setStarSize(self, size: int):
        """Set logical square star size."""
        self._starSize = max(10, int(size))
        self.setFixedSize(self._starSize, self._starSize)
        self.update()

    def starSize(self) -> int:
        """Return logical star size."""
        return self._starSize

    def setActiveColor(self, color: Union[QColor, str]):
        """Set color used for the filled star portion."""
        self._activeColor = QColor(color)
        self.update()

    def setInactiveColor(self, color: Union[QColor, str]):
        """Set color used for the unfilled star portion."""
        self._inactiveColor = QColor(color)
        self.update()

    def _effectiveActiveColor(self) -> QColor:
        if self._activeColor.isValid():
            return self._activeColor
        return QColor(255, 193, 7) if isDarkTheme() else QColor(245, 166, 35)

    def _effectiveInactiveColor(self) -> QColor:
        if self._inactiveColor.isValid():
            return self._inactiveColor
        return QColor(255, 255, 255, 42) if isDarkTheme() else QColor(0, 0, 0, 32)

    def enterEvent(self, e):
        self._hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._interactive and self.isEnabled() and e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if self._interactive and self.isEnabled() and e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
            e.accept()
            return
        super().keyPressEvent(e)

    def sizeHint(self) -> QSize:
        return QSize(self._starSize, self._starSize)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.42)

        rect = QRectF(self.rect())
        if self._interactive and self._hovered and self.isEnabled():
            rect = rect.adjusted(0.5, 0.5, -0.5, -0.5)
        path = _buildStarPath(rect)

        # Unfilled base
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._effectiveInactiveColor())
        painter.drawPath(path)

        # Clipped filled portion
        if self._fillRatio > 0.0:
            painter.save()
            painter.setClipPath(path)
            fillW = self.width() * self._fillRatio
            painter.setBrush(self._effectiveActiveColor())
            painter.drawRect(QRectF(0.0, 0.0, fillW, float(self.height())))
            painter.restore()

        if self.hasFocus():
            paint_focus_ring(painter, self, 4.0)


class SingleScoreWidget(QWidget):
    """Interactive single-row star rating widget supporting full and half stars."""

    scoreChanged = Signal(float)
    hoverScoreChanged = Signal(float)

    def __init__(self, maxScore: int = 5, score: float = 0.0,
                 allowHalf: bool = True, readOnly: bool = False,
                 starSize: int = 24, spacing: int = 4,
                 showValueText: bool = False, allowClear: bool = False,
                 parent: Optional[QWidget] = None):
        """Initialize a SingleScoreWidget.

        Parameters
        ----------
        maxScore: int
            Total number of stars.
        score: float
            Initial score in [0, maxScore].
        allowHalf: bool
            Allow 0.5 step precision.
        readOnly: bool
            Disable pointer/keyboard editing.
        starSize: int
            Logical star size in pixels.
        spacing: int
            Spacing between stars.
        showValueText: bool
            Display numeric score text next to stars.
        allowClear: bool
            Clicking the currently selected score resets it to 0.
        parent: QWidget, optional
            Parent widget.
        """
        super().__init__(parent)
        self._maxScore = max(1, int(maxScore))
        self._score = 0.0
        self._hoverScore: Optional[float] = None
        self._allowHalf = bool(allowHalf)
        self._readOnly = bool(readOnly)
        self._allowClear = bool(allowClear)
        self._starSize = max(12, int(starSize))
        self._spacing = max(0, int(spacing))
        self._activeColor = QColor()
        self._inactiveColor = QColor()
        self._stars: List[StarWidget] = []

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(2, 2, 2, 2)
        self.hBoxLayout.setSpacing(self._spacing)

        self.starsContainer = QWidget(self)
        self.starsLayout = QHBoxLayout(self.starsContainer)
        self.starsLayout.setContentsMargins(0, 0, 0, 0)
        self.starsLayout.setSpacing(self._spacing)

        self.valueLabel = BodyLabel(self)
        setFont(self.valueLabel, 13, QFont.Medium)
        self.valueLabel.setVisible(bool(showValueText))

        self.hBoxLayout.addWidget(self.starsContainer, 0, Qt.AlignVCenter)
        self.hBoxLayout.addSpacing(4)
        self.hBoxLayout.addWidget(self.valueLabel, 0, Qt.AlignVCenter)
        self.hBoxLayout.addStretch(1)

        self.setMouseTracking(True)
        self.starsContainer.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus if not self._readOnly else Qt.NoFocus)
        if not self._readOnly:
            self.setCursor(Qt.PointingHandCursor)

        self._rebuildStars()
        self.setScore(score, emitSignal=False)
        subscribe_material_surface(self, self.update)

    def _rebuildStars(self):
        while self.starsLayout.count():
            item = self.starsLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._stars.clear()
        for _ in range(self._maxScore):
            star = StarWidget(0.0, self._starSize, self.starsContainer, interactive=False)
            star.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            if self._activeColor.isValid():
                star.setActiveColor(self._activeColor)
            if self._inactiveColor.isValid():
                star.setInactiveColor(self._inactiveColor)
            self.starsLayout.addWidget(star)
            self._stars.append(star)
        self._syncStars()

    def _normalizeScore(self, value: float) -> float:
        clamped = _clamp(float(value), 0.0, float(self._maxScore))
        if self._allowHalf:
            return round(clamped * 2.0) / 2.0
        return float(round(clamped))

    def _scoreFromPos(self, x: float) -> float:
        if not self._stars:
            return 0.0
        step = self._starSize + self._spacing
        if x <= 0:
            return 0.5 if self._allowHalf else 1.0
        index = int(x // step)
        if index >= self._maxScore:
            return float(self._maxScore)
        offset = x - index * step
        if self._allowHalf and offset < self._starSize / 2.0:
            return index + 0.5
        return float(index + 1)

    def _syncStars(self):
        display = self._hoverScore if self._hoverScore is not None else self._score
        for i, star in enumerate(self._stars):
            ratio = _clamp(display - i, 0.0, 1.0)
            star.setFillRatio(ratio)
        self.valueLabel.setText(f"{display:g} / {self._maxScore}")

    def score(self) -> float:
        """Return current selected score."""
        return self._score

    def setScore(self, score: float, emitSignal: bool = True):
        """Set current score, clamped and snapped according to ``allowHalf``."""
        newScore = self._normalizeScore(score)
        changed = newScore != self._score
        self._score = newScore
        self._syncStars()
        if changed and emitSignal:
            self.scoreChanged.emit(self._score)

    def maxScore(self) -> int:
        """Return maximum score (number of stars)."""
        return self._maxScore

    def setMaxScore(self, maxScore: int):
        """Update star count and clamp current score."""
        self._maxScore = max(1, int(maxScore))
        self._rebuildStars()
        self.setScore(self._score)

    def isReadOnly(self) -> bool:
        """Return whether editing is disabled."""
        return self._readOnly

    def setReadOnly(self, readOnly: bool):
        """Enable or disable read-only mode."""
        self._readOnly = bool(readOnly)
        self.setFocusPolicy(Qt.NoFocus if self._readOnly else Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor if self._readOnly else Qt.PointingHandCursor)
        if self._readOnly and self._hoverScore is not None:
            self._hoverScore = None
            self._syncStars()

    def isAllowHalf(self) -> bool:
        """Return whether half-star increments are enabled."""
        return self._allowHalf

    def setAllowHalf(self, allowHalf: bool):
        """Enable or disable half-star precision."""
        self._allowHalf = bool(allowHalf)
        self.setScore(self._score)

    def setShowValueText(self, show: bool):
        """Show or hide numeric score label."""
        self.valueLabel.setVisible(bool(show))

    def setAllowClear(self, allowClear: bool):
        """Allow clearing score by clicking the already-selected value."""
        self._allowClear = bool(allowClear)

    def setColors(self, active: Union[QColor, str], inactive: Optional[Union[QColor, str]] = None):
        """Set custom active and optional inactive star colors."""
        self._activeColor = QColor(active)
        if inactive is not None:
            self._inactiveColor = QColor(inactive)
        for star in self._stars:
            if self._activeColor.isValid():
                star.setActiveColor(self._activeColor)
            if self._inactiveColor.isValid():
                star.setInactiveColor(self._inactiveColor)

    def clear(self):
        """Reset score to zero."""
        self.setScore(0.0)

    def mouseMoveEvent(self, e):
        if not self._readOnly and self.isEnabled():
            localX = self.starsContainer.mapFrom(self, e.position().toPoint()).x()
            if 0 <= localX <= self.starsContainer.width():
                hs = self._normalizeScore(self._scoreFromPos(float(localX)))
                if hs != self._hoverScore:
                    self._hoverScore = hs
                    self._syncStars()
                    self.hoverScoreChanged.emit(hs)
            elif self._hoverScore is not None:
                self._hoverScore = None
                self._syncStars()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        if self._hoverScore is not None:
            self._hoverScore = None
            self._syncStars()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self._readOnly and self.isEnabled():
            localX = self.starsContainer.mapFrom(self, e.position().toPoint()).x()
            if 0 <= localX <= self.starsContainer.width() + 4:
                picked = self._normalizeScore(self._scoreFromPos(float(localX)))
                if self._allowClear and picked == self._score:
                    self.setScore(0.0)
                else:
                    self.setScore(picked)
                e.accept()
                return
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if self._readOnly or not self.isEnabled():
            return super().keyPressEvent(e)
        step = 0.5 if self._allowHalf else 1.0
        if e.key() == Qt.Key_Right:
            self.setScore(self._score + step)
            e.accept()
        elif e.key() == Qt.Key_Left:
            self.setScore(self._score - step)
            e.accept()
        elif e.key() == Qt.Key_Home or e.key() == Qt.Key_0:
            self.setScore(0.0)
            e.accept()
        elif e.key() == Qt.Key_End:
            self.setScore(float(self._maxScore))
            e.accept()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.hasFocus():
            painter = QPainter(self)
            painter.setRenderHints(QPainter.Antialiasing)
            paint_focus_ring(painter, self, 5.0)


class MultiScoreWidget(QWidget):
    """Multi-dimension interactive rating panel with optional average readout."""

    scoreChanged = Signal(str, float)
    scoresChanged = Signal(dict)

    def __init__(self, items: Optional[Sequence[Union[str, Tuple[str, float], Tuple[str, str, float]]]] = None,
                 maxScore: int = 5, allowHalf: bool = True, readOnly: bool = False,
                 showAverage: bool = True, starSize: int = 20,
                 parent: Optional[QWidget] = None):
        """Initialize a MultiScoreWidget.

        Parameters
        ----------
        items: sequence, optional
            Initial dimensions as ``label``, ``(label, score)``, or ``(key, label, score)``.
        maxScore: int
            Maximum score per dimension.
        allowHalf: bool
            Allow half-star precision.
        readOnly: bool
            Disable editing across all dimensions.
        showAverage: bool
            Show summary average score row.
        starSize: int
            Logical star size in pixels.
        parent: QWidget, optional
            Parent widget.
        """
        super().__init__(parent)
        self._maxScore = max(1, int(maxScore))
        self._allowHalf = bool(allowHalf)
        self._readOnly = bool(readOnly)
        self._showAverage = bool(showAverage)
        self._starSize = max(12, int(starSize))
        self._entries: Dict[str, Tuple[QLabel, SingleScoreWidget]] = {}

        self.mainLayout = QVBoxLayout(self)
        self.mainLayout.setContentsMargins(0, 0, 0, 0)
        self.mainLayout.setSpacing(8)

        self.gridLayout = QGridLayout()
        self.gridLayout.setContentsMargins(0, 0, 0, 0)
        self.gridLayout.setHorizontalSpacing(14)
        self.gridLayout.setVerticalSpacing(8)
        self.mainLayout.addLayout(self.gridLayout)

        self.avgRow = QWidget(self)
        avgLayout = QHBoxLayout(self.avgRow)
        avgLayout.setContentsMargins(0, 4, 0, 0)
        avgLayout.setSpacing(10)
        self.avgTitleLabel = BodyLabel(self.tr("Average"), self.avgRow)
        setFont(self.avgTitleLabel, 13, QFont.DemiBold)
        self.avgScoreWidget = SingleScoreWidget(
            self._maxScore, 0.0, allowHalf=True, readOnly=True,
            starSize=self._starSize, showValueText=True, parent=self.avgRow
        )
        avgLayout.addWidget(self.avgTitleLabel)
        avgLayout.addWidget(self.avgScoreWidget, 1)
        self.mainLayout.addWidget(self.avgRow)
        self.avgRow.setVisible(self._showAverage)

        if items:
            self.setItems(items)

    def _clearEntries(self):
        while self.gridLayout.count():
            item = self.gridLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._entries.clear()

    def setItems(self, items: Sequence[Union[str, Tuple[str, float], Tuple[str, str, float]]]):
        """Replace all rating dimensions."""
        self._clearEntries()
        for entry in items:
            if isinstance(entry, str):
                self.addItem(entry, entry, 0.0, emitSignal=False)
            elif len(entry) == 2:
                label, val = entry
                self.addItem(str(label), str(label), float(val), emitSignal=False)
            elif len(entry) == 3:
                key, label, val = entry
                self.addItem(str(key), str(label), float(val), emitSignal=False)
            else:
                raise ValueError(f"Unsupported MultiScoreWidget item: {entry!r}")
        self._updateAverage()

    def addItem(self, key: str, label: str, score: float = 0.0, emitSignal: bool = True):
        """Add a rating dimension row keyed by ``key``."""
        key = str(key)
        if key in self._entries:
            self.setScore(key, score)
            self._entries[key][0].setText(str(label))
            return
        row = len(self._entries)
        lbl = BodyLabel(str(label), self)
        setFont(lbl, 13)
        rating = SingleScoreWidget(
            self._maxScore, score, allowHalf=self._allowHalf,
            readOnly=self._readOnly, starSize=self._starSize,
            showValueText=True, parent=self
        )
        rating.scoreChanged.connect(lambda val, k=key: self._onItemScoreChanged(k, val))
        self.gridLayout.addWidget(lbl, row, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.gridLayout.addWidget(rating, row, 1, Qt.AlignLeft | Qt.AlignVCenter)
        self._entries[key] = (lbl, rating)
        self._updateAverage()
        if emitSignal:
            self.scoresChanged.emit(self.scores())

    def removeItem(self, key: str):
        """Remove a rating dimension by key."""
        entry = self._entries.pop(key, None)
        if entry is None:
            return
        lbl, rating = entry
        self.gridLayout.removeWidget(lbl)
        self.gridLayout.removeWidget(rating)
        lbl.deleteLater()
        rating.deleteLater()
        self._updateAverage()
        self.scoresChanged.emit(self.scores())

    def _onItemScoreChanged(self, key: str, value: float):
        self._updateAverage()
        self.scoreChanged.emit(key, value)
        self.scoresChanged.emit(self.scores())

    def _updateAverage(self):
        avg = self.averageScore()
        self.avgScoreWidget.setScore(avg, emitSignal=False)
        self.avgScoreWidget.valueLabel.setText(f"{avg:.2f} / {self._maxScore}")

    def score(self, key: str) -> float:
        """Return score for dimension ``key``."""
        if key not in self._entries:
            raise KeyError(f"Unknown score dimension: {key!r}")
        return self._entries[key][1].score()

    def setScore(self, key: str, value: float):
        """Set score for dimension ``key``."""
        if key not in self._entries:
            raise KeyError(f"Unknown score dimension: {key!r}")
        self._entries[key][1].setScore(value)

    def scores(self) -> Dict[str, float]:
        """Return dictionary mapping dimension keys to their current scores."""
        return {k: widget.score() for k, (_lbl, widget) in self._entries.items()}

    def setScores(self, mapping: Dict[str, float]):
        """Batch-update scores from a dictionary."""
        for k, v in mapping.items():
            if k in self._entries:
                self._entries[k][1].setScore(v, emitSignal=False)
        self._updateAverage()
        self.scoresChanged.emit(self.scores())

    def averageScore(self) -> float:
        """Return mean score across all dimensions (0.0 if empty)."""
        if not self._entries:
            return 0.0
        return sum(widget.score() for _lbl, widget in self._entries.values()) / len(self._entries)

    def setReadOnly(self, readOnly: bool):
        """Enable or disable read-only mode for all dimensions."""
        self._readOnly = bool(readOnly)
        for _lbl, widget in self._entries.values():
            widget.setReadOnly(self._readOnly)

    def setMaxScore(self, maxScore: int):
        """Update maximum score across all dimensions."""
        self._maxScore = max(1, int(maxScore))
        for _lbl, widget in self._entries.values():
            widget.setMaxScore(self._maxScore)
        self.avgScoreWidget.setMaxScore(self._maxScore)
        self._updateAverage()

    def setAllowHalf(self, allowHalf: bool):
        """Toggle half-star precision across all dimensions."""
        self._allowHalf = bool(allowHalf)
        for _lbl, widget in self._entries.values():
            widget.setAllowHalf(self._allowHalf)

    def setShowAverage(self, show: bool):
        """Show or hide the average summary row."""
        self._showAverage = bool(show)
        self.avgRow.setVisible(self._showAverage)

    def clear(self):
        """Reset all dimensions to zero."""
        for _lbl, widget in self._entries.values():
            widget.setScore(0.0, emitSignal=False)
        self._updateAverage()
        self.scoresChanged.emit(self.scores())
