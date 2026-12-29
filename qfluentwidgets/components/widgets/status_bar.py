# coding:utf-8
"""StatusBar container with left message, right permanent widgets, separators, and timed messages."""
from typing import List, Optional
import weakref

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.material_surface import (
    subscribe_material_surface,
    surface_spec,
    unsubscribe_material_surface,
)
from ._m3_utils import ElidedLabel, isQtValid


class _StatusSeparator(QWidget):
    """Subtle vertical divider styled via semantic border tokens."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedWidth(1)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def paintEvent(self, event):
        painter = QPainter(self)
        enabled = self.isEnabled()
        spec = surface_spec(self, "nav", "normal" if enabled else "disabled")
        color = (
            spec.border
            if (enabled or spec.highContrast)
            else semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
        )
        painter.setPen(QPen(color, spec.borderWidth))
        margin = max(4, self.height() // 5)
        painter.drawLine(0, margin, 0, max(margin, self.height() - margin))


class StatusBar(QWidget):
    """Fluent status bar supporting elided messages, timeouts, left/right widget areas, and density."""

    messageChanged = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._persistentMessage = ""
        self._tempMessage: Optional[str] = None
        self._addedWidgets: List[QWidget] = []

        self._messageTimer = QTimer(self)
        self._messageTimer.setSingleShot(True)
        self._messageTimer.timeout.connect(self._onMessageTimeout)

        self._layout = QHBoxLayout(self)
        self._messageLabel = ElidedLabel("", self, Qt.ElideRight)
        self._messageLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._messageLabel.setMinimumWidth(0)
        self._leftLayout = QHBoxLayout()
        self._rightLayout = QHBoxLayout()
        self._leftLayout.setContentsMargins(0, 0, 0, 0)
        self._rightLayout.setContentsMargins(0, 0, 0, 0)

        self._layout.addWidget(self._messageLabel, 1)
        self._layout.addLayout(self._leftLayout, 0)
        self._layout.addLayout(self._rightLayout, 0)

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName("状态栏")

        subscribe_material_surface(self, self._onTokensChanged)
        _self_ref = weakref.ref(self)

        def _cleanup_on_destroyed():
            w = _self_ref()
            if w is not None:
                w._cleanup()

        self.destroyed[()].connect(_cleanup_on_destroyed)
        self._applyMetrics()
        self._applyColors()

    # ------------------------------------------------------------------
    # Message API
    # ------------------------------------------------------------------
    def currentMessage(self) -> str:
        return self._tempMessage if self._tempMessage is not None else self._persistentMessage

    def persistentMessage(self) -> str:
        return self._persistentMessage

    def setPersistentMessage(self, text: str):
        text = "" if text is None else str(text)
        self._persistentMessage = text
        if self._tempMessage is None:
            self._messageLabel.setText(text)
            self.messageChanged.emit(text)

    def showMessage(self, text: str, timeout: int = 0):
        """Display a message, optionally auto-clearing after timeout milliseconds."""
        text = "" if text is None else str(text)
        self._messageTimer.stop()
        self._tempMessage = text
        self._messageLabel.setText(text)
        self.messageChanged.emit(text)
        if timeout and int(timeout) > 0:
            self._messageTimer.start(int(timeout))

    def clearMessage(self):
        """Cancel any active temporary message timer and restore the persistent message."""
        had_temp = self._tempMessage is not None
        self._messageTimer.stop()
        self._tempMessage = None
        self._messageLabel.setText(self._persistentMessage)
        if had_temp:
            self.messageChanged.emit(self._persistentMessage)

    def cancelMessageTimer(self):
        """Stop the pending message expiration timer without changing the displayed text."""
        if self._messageTimer is not None and isQtValid(self._messageTimer):
            self._messageTimer.stop()

    def isMessageTimerActive(self) -> bool:
        return (
            self._messageTimer is not None
            and isQtValid(self._messageTimer)
            and self._messageTimer.isActive()
        )

    def _onMessageTimeout(self):
        if not isQtValid(self):
            return
        self.clearMessage()

    # ------------------------------------------------------------------
    # Widget areas
    # ------------------------------------------------------------------
    def addWidget(self, widget: QWidget, stretch: int = 0):
        """Add a widget to the left area next to the status message."""
        if widget is None:
            return
        self._leftLayout.addWidget(widget, stretch)
        if widget not in self._addedWidgets:
            self._addedWidgets.append(widget)

    def addPermanentWidget(self, widget: QWidget, stretch: int = 0):
        """Add a widget pinned to the right permanent area."""
        if widget is None:
            return
        self._rightLayout.addWidget(widget, stretch)
        if widget not in self._addedWidgets:
            self._addedWidgets.append(widget)

    def addSeparator(self, permanent: bool = False) -> QWidget:
        """Add a themed vertical divider to the left or right area."""
        sep = _StatusSeparator(self)
        if permanent:
            self.addPermanentWidget(sep)
        else:
            self.addWidget(sep)
        return sep

    def removeWidget(self, widget: QWidget):
        """Remove a previously added widget from either area."""
        if widget is None:
            return
        self._leftLayout.removeWidget(widget)
        self._rightLayout.removeWidget(widget)
        if widget in self._addedWidgets:
            self._addedWidgets.remove(widget)
        widget.setParent(None)

    def widgets(self) -> List[QWidget]:
        return [w for w in self._addedWidgets if isQtValid(w)]

    def isEmpty(self) -> bool:
        return not self.currentMessage() and not self.widgets()

    def messageLabel(self) -> ElidedLabel:
        return self._messageLabel

    # ------------------------------------------------------------------
    # Theme, density & lifecycle
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        for w in self._addedWidgets:
            if isinstance(w, _StatusSeparator) and isQtValid(w):
                w.update()
        self.update()

    def _applyMetrics(self):
        height = designMetric("statusBarHeight", self, 30)
        font_size = designMetric("statusBarFontSize", self, 12)
        pad_x = designMetric("statusBarPaddingX", self, 12)
        spacing = designMetric("statusBarSpacing", self, 8)
        self.setFixedHeight(height)
        self._messageLabel.setFont(getFont(font_size))
        self._layout.setContentsMargins(pad_x, 0, pad_x, 0)
        self._layout.setSpacing(spacing)
        self._leftLayout.setSpacing(spacing)
        self._rightLayout.setSpacing(spacing)

    def _applyColors(self):
        enabled = self.isEnabled()
        spec = surface_spec(self, "nav", "normal" if enabled else "disabled")
        fg = spec.secondaryForeground if enabled else spec.foreground
        pal = self._messageLabel.palette()
        pal.setColor(self._messageLabel.foregroundRole(), fg)
        self._messageLabel.setPalette(pal)

    def _cleanup(self, _obj=None):
        unsubscribe_material_surface(self)
        if self._messageTimer is not None and isQtValid(self._messageTimer):
            self._messageTimer.stop()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange and hasattr(self, "_messageLabel"):
            self._applyColors()
            self.update()
        elif event.type() == QEvent.ParentChange and hasattr(self, "_messageLabel"):
            subscribe_material_surface(self, self._onTokensChanged)
            self._onTokensChanged()
            designTokens._dispatch(scope=self)

    def closeEvent(self, event):
        self.cancelMessageTimer()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        enabled = self.isEnabled()
        spec = surface_spec(self, "nav", "normal" if enabled else "disabled")
        if enabled or spec.highContrast or spec.effectsAllowed:
            bg = spec.background
            border = spec.border
        else:
            bg = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
        if bg.alpha() > 0:
            painter.fillRect(self.rect(), bg)
        border_w = spec.borderWidth
        painter.setPen(QPen(border, border_w))
        y = max(0, border_w // 2)
        painter.drawLine(0, y, self.width(), y)
