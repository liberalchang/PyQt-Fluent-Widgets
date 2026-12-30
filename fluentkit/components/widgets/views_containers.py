# coding:utf-8
"""NoInternetStatusWidget and Fluent ToolBox accordion container."""
from dataclasses import dataclass
from typing import List, Optional, Union

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QIcon, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIcon, FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ._m3_utils import paintIcon
from .state_view import EmptyState


class NoInternetStatusWidget(EmptyState):
    """Offline/no-internet status panel with themed icon, copy, and retry action."""

    retryRequested = Signal()

    def __init__(
        self,
        title: str = "无网络连接",
        description: str = "无法连接到网络，请检查您的网络设置后重试。",
        retryText: str = "重试",
        parent: Optional[QWidget] = None,
        *,
        showRetryButton: bool = True,
        icon: Optional[Union[str, QIcon, FluentIconBase, QWidget]] = None,
    ):
        """Initialize NoInternetStatusWidget.

        Parameters
        ----------
        title: str, default "无网络连接"
            Heading displayed below the offline icon.
        description: str
            Helpful subtitle explaining the offline state.
        retryText: str, default "重试"
            Label for the primary retry action button.
        parent: QWidget, optional
            Parent widget.
        showRetryButton: bool, default True
            Whether to display the retry button.
        icon: str | QIcon | FluentIconBase | QWidget, optional
            Custom icon; defaults to ``FluentIcon.WIFI``.
        """
        self._retryText = retryText
        self._showRetryButton = bool(showRetryButton)
        super().__init__(
            title=title,
            description=description,
            icon=icon if icon is not None else FluentIcon.WIFI,
            parent=parent,
        )
        self.setStateTone(SemanticColor.WARNING)
        self.setAccessibleName(title or "无网络连接")
        if self._showRetryButton and self._retryText:
            self.setPrimaryAction(self._retryText, self.retryRequested.emit, icon=FluentIcon.SYNC)

    def retryText(self) -> str:
        """Return label text for the retry button."""
        return self._retryText

    def setRetryText(self, text: str):
        """Update label text for the retry button."""
        self._retryText = "" if text is None else str(text)
        if self._showRetryButton and self._retryText:
            self.setPrimaryAction(self._retryText, self.retryRequested.emit, icon=FluentIcon.SYNC)
        elif not self._retryText:
            self.clearPrimaryAction()

    def setShowRetryButton(self, visible: bool):
        """Show or hide the primary retry action button."""
        self._showRetryButton = bool(visible)
        if self._showRetryButton and self._retryText:
            self.setPrimaryAction(self._retryText, self.retryRequested.emit, icon=FluentIcon.SYNC)
        else:
            self.clearPrimaryAction()

    def isRetryButtonVisible(self) -> bool:
        """Return whether the retry button is configured to display."""
        return self._showRetryButton and self.primaryButton() is not None

    def retryButton(self):
        """Return the retry button widget, or None if hidden."""
        return self.primaryButton()


class _ToolBoxHeader(QAbstractButton):
    """Collapsible accordion header button with chevron indicator and keyboard support."""

    def __init__(
        self,
        text: str,
        icon: Optional[Union[str, QIcon, FluentIconBase]],
        owner: "ToolBox",
    ):
        super().__init__(owner)
        self._owner = owner
        self._icon = icon
        self._expanded = False
        self._hovered = False

        self.setText("" if text is None else str(text))
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(designMetric("toolBoxHeaderHeight", widget=self, default=40))
        self.setFont(getFont(designMetric("toolBoxFontSize", widget=self, default=13)))
        self.setAccessibleName(self.text())
        designTokens.subscribe(self, self._onTokensChanged)

    def _onTokensChanged(self):
        self.setFixedHeight(designMetric("toolBoxHeaderHeight", widget=self, default=40))
        self.setFont(getFont(designMetric("toolBoxFontSize", widget=self, default=13)))
        self.update()

    def setExpanded(self, expanded: bool):
        self._expanded = bool(expanded)
        self.setChecked(self._expanded)
        self.update()

    def isExpanded(self) -> bool:
        return self._expanded

    def itemIcon(self):
        return self._icon

    def setItemIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        self._icon = icon
        self.update()

    def enterEvent(self, e):
        self._hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.update()
        super().leaveEvent(e)

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        key = e.key()
        if key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
            if self._owner._handleHeaderArrowKey(self, key):
                e.accept()
                return
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.click()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        enabled = self.isEnabled()
        spec = control_state_spec(
            self,
            SurfaceRole.CARD,
            hovered=self._hovered,
            pressed=self.isDown(),
            selected=self._expanded,
            disabled=not enabled,
        )
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(spec.background)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(rect, 6, 6)

        # Left accent bar when expanded
        if self._expanded and enabled:
            painter.setPen(Qt.NoPen)
            painter.setBrush(spec.accent)
            painter.drawRoundedRect(QRectF(rect.left() + 2, rect.top() + 9, 3, rect.height() - 18), 1.5, 1.5)

        fg = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        x = rect.left() + 14.0
        cy = rect.center().y()
        if self._icon is not None:
            paintIcon(self._icon, painter, QRectF(x, cy - 8, 16, 16), color=fg, enabled=enabled)
            x += 24.0

        painter.setPen(fg)
        painter.setFont(self.font())
        text_rect = QRectF(x, rect.top(), max(0.0, rect.right() - 34.0 - x), rect.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())

        # Chevron arrow
        cx = rect.right() - 18.0
        pen = QPen(fg, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        if self._expanded:
            painter.drawLine(QPointF(cx - 4.5, cy + 2), QPointF(cx, cy - 2.5))
            painter.drawLine(QPointF(cx, cy - 2.5), QPointF(cx + 4.5, cy + 2))
        else:
            painter.drawLine(QPointF(cx - 4.5, cy - 2), QPointF(cx, cy + 2.5))
            painter.drawLine(QPointF(cx, cy + 2.5), QPointF(cx + 4.5, cy - 2))

        if self.hasFocus() and enabled:
            paint_focus_ring(painter, self, 6.0)


@dataclass
class _ToolBoxEntry:
    header: _ToolBoxHeader
    container: QFrame
    bodyLayout: QVBoxLayout
    widget: QWidget


class ToolBox(QWidget):
    """Fluent accordion toolbox hosting collapsible titled sections.

    Supports both exclusive single-open mode (default, matching ``QToolBox``)
    and multi-expand mode via ``setMultipleExpand(True)``.
    """

    currentChanged = Signal(int)
    itemToggled = Signal(int, bool)

    def __init__(self, parent: Optional[QWidget] = None, *, multipleExpand: bool = False):
        """Initialize ToolBox.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        multipleExpand: bool, default False
            When True, multiple sections may remain expanded simultaneously.
        """
        super().__init__(parent=parent)
        self._entries: List[_ToolBoxEntry] = []
        self._currentIndex = -1
        self._multipleExpand = bool(multipleExpand)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(6)
        self.vBoxLayout.addStretch(1)

        self.setAccessibleName("工具箱")
        subscribe_material_surface(self, self._applyContainerStyles)

    def _applyContainerStyles(self):
        spec = surface_spec(self, SurfaceRole.CARD, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()})"
        )
        for entry in self._entries:
            entry.container.setStyleSheet(
                f"QFrame#toolBoxPanel {{ border: 1px solid {border_rgba}; "
                f"border-radius: 6px; background: transparent; }}"
            )
            entry.header.update()

    def isMultipleExpand(self) -> bool:
        """Return whether multiple toolbox panels can be expanded at once."""
        return self._multipleExpand

    def setMultipleExpand(self, enabled: bool):
        """Enable or disable simultaneous expansion of multiple panels."""
        self._multipleExpand = bool(enabled)
        if not self._multipleExpand:
            keep = self._currentIndex if 0 <= self._currentIndex < len(self._entries) else -1
            for i, entry in enumerate(self._entries):
                want = i == keep
                if entry.header.isExpanded() != want:
                    entry.header.setExpanded(want)
                    entry.container.setVisible(want)

    def addItem(
        self,
        widget: QWidget,
        text: str,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
    ) -> int:
        """Append a collapsible section and return its index."""
        return self.insertItem(len(self._entries), widget, text, icon=icon)

    def insertItem(
        self,
        index: int,
        widget: QWidget,
        text: str,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
    ) -> int:
        """Insert a collapsible section at index and return the actual index."""
        if widget is None:
            raise ValueError("ToolBox item widget cannot be None.")
        if index < 0 or index > len(self._entries):
            index = len(self._entries)

        header = _ToolBoxHeader(text, icon, self)
        container = QFrame(self)
        container.setObjectName("toolBoxPanel")
        body_layout = QVBoxLayout(container)
        body_layout.setContentsMargins(10, 10, 10, 10)
        body_layout.addWidget(widget)
        widget.show()

        entry = _ToolBoxEntry(header=header, container=container, bodyLayout=body_layout, widget=widget)
        header.clicked.connect(lambda _checked=False, e=entry: self._onHeaderClicked(e))

        self._entries.insert(index, entry)
        self._rebuildLayout()
        self._applyContainerStyles()

        if len(self._entries) == 1:
            self._currentIndex = 0
            header.setExpanded(True)
            container.show()
            self.currentChanged.emit(0)
        else:
            if index <= self._currentIndex and self._currentIndex >= 0:
                self._currentIndex += 1
            header.setExpanded(False)
            container.hide()

        return index

    def _rebuildLayout(self):
        while self.vBoxLayout.count():
            self.vBoxLayout.takeAt(0)
        for entry in self._entries:
            self.vBoxLayout.addWidget(entry.header)
            self.vBoxLayout.addWidget(entry.container)
        self.vBoxLayout.addStretch(1)

    def removeItem(self, index: int):
        """Remove section at index without deleting its content widget."""
        if not 0 <= index < len(self._entries):
            return
        entry = self._entries.pop(index)
        entry.bodyLayout.removeWidget(entry.widget)
        entry.widget.setParent(None)
        self.vBoxLayout.removeWidget(entry.header)
        self.vBoxLayout.removeWidget(entry.container)
        entry.header.hide()
        entry.container.hide()
        entry.header.deleteLater()
        entry.container.deleteLater()

        old_idx = self._currentIndex
        if not self._entries:
            self._currentIndex = -1
            if old_idx != -1:
                self.currentChanged.emit(-1)
        elif index < old_idx:
            self._currentIndex = old_idx - 1
        elif index == old_idx:
            new_idx = min(index, len(self._entries) - 1)
            self._currentIndex = new_idx
            self._entries[new_idx].header.setExpanded(True)
            self._entries[new_idx].container.show()
            self.currentChanged.emit(new_idx)

    def clear(self):
        """Remove all toolbox sections without deleting content widgets."""
        while self._entries:
            entry = self._entries.pop()
            entry.bodyLayout.removeWidget(entry.widget)
            entry.widget.setParent(None)
            entry.header.hide()
            entry.container.hide()
            entry.header.deleteLater()
            entry.container.deleteLater()
        had = self._currentIndex != -1
        self._currentIndex = -1
        if had:
            self.currentChanged.emit(-1)

    def count(self) -> int:
        """Return total number of sections."""
        return len(self._entries)

    def currentIndex(self) -> int:
        """Return index of current active section, or -1 if empty."""
        return self._currentIndex

    def setCurrentIndex(self, index: int):
        """Expand section at index and collapse others when in exclusive mode."""
        if not 0 <= index < len(self._entries):
            return
        old = self._currentIndex
        self._currentIndex = index
        if self._multipleExpand:
            self.setExpanded(index, True)
        else:
            for i, entry in enumerate(self._entries):
                want = i == index
                if entry.header.isExpanded() != want:
                    entry.header.setExpanded(want)
                    entry.container.setVisible(want)
                    self.itemToggled.emit(i, want)
        if index != old:
            self.currentChanged.emit(index)

    def currentWidget(self) -> Optional[QWidget]:
        """Return widget of the current active section, or None."""
        return self.widget(self._currentIndex)

    def setCurrentWidget(self, widget: QWidget):
        """Activate the section containing widget."""
        idx = self.indexOf(widget)
        if idx >= 0:
            self.setCurrentIndex(idx)

    def widget(self, index: int) -> Optional[QWidget]:
        """Return content widget at index, or None."""
        if 0 <= index < len(self._entries):
            return self._entries[index].widget
        return None

    def indexOf(self, widget: QWidget) -> int:
        """Return index of the section containing widget, or -1."""
        for i, entry in enumerate(self._entries):
            if entry.widget is widget:
                return i
        return -1

    def isExpanded(self, index: int) -> bool:
        """Return whether section at index is currently expanded."""
        if 0 <= index < len(self._entries):
            return self._entries[index].header.isExpanded()
        return False

    def setExpanded(self, index: int, expanded: bool):
        """Expand or collapse section at index."""
        if not 0 <= index < len(self._entries):
            return
        target = bool(expanded)
        entry = self._entries[index]
        if target and not self._multipleExpand:
            self.setCurrentIndex(index)
            return
        if entry.header.isExpanded() == target:
            return
        entry.header.setExpanded(target)
        entry.container.setVisible(target)
        self.itemToggled.emit(index, target)
        if target:
            old = self._currentIndex
            self._currentIndex = index
            if old != index:
                self.currentChanged.emit(index)

    def itemText(self, index: int) -> str:
        """Return title text of section at index."""
        return self._entries[index].header.text() if 0 <= index < len(self._entries) else ""

    def setItemText(self, index: int, text: str):
        """Update title text of section at index."""
        if 0 <= index < len(self._entries):
            hdr = self._entries[index].header
            hdr.setText("" if text is None else str(text))
            hdr.setAccessibleName(hdr.text())

    def itemIcon(self, index: int) -> QIcon:
        """Return icon of section at index as a QIcon."""
        if not 0 <= index < len(self._entries):
            return QIcon()
        icon = self._entries[index].header.itemIcon()
        if isinstance(icon, QIcon):
            return icon
        if isinstance(icon, FluentIconBase):
            return icon.icon()
        if isinstance(icon, str):
            return QIcon(icon)
        return QIcon()

    def setItemIcon(self, index: int, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        """Update icon of section at index."""
        if 0 <= index < len(self._entries):
            self._entries[index].header.setItemIcon(icon)

    def isItemEnabled(self, index: int) -> bool:
        """Return whether section at index is enabled."""
        return self._entries[index].header.isEnabled() if 0 <= index < len(self._entries) else False

    def setItemEnabled(self, index: int, enabled: bool):
        """Enable or disable section header and content at index."""
        if 0 <= index < len(self._entries):
            entry = self._entries[index]
            entry.header.setEnabled(bool(enabled))
            entry.container.setEnabled(bool(enabled))

    def itemToolTip(self, index: int) -> str:
        """Return tooltip text of section header at index."""
        return self._entries[index].header.toolTip() if 0 <= index < len(self._entries) else ""

    def setItemToolTip(self, index: int, tip: str):
        """Set tooltip text for section header at index."""
        if 0 <= index < len(self._entries):
            self._entries[index].header.setToolTip(tip)

    def headerAt(self, index: int) -> Optional[QAbstractButton]:
        """Return header button widget at index, or None."""
        if 0 <= index < len(self._entries):
            return self._entries[index].header
        return None

    def _onHeaderClicked(self, entry: _ToolBoxEntry):
        if entry not in self._entries:
            return
        idx = self._entries.index(entry)
        if not entry.header.isEnabled():
            return
        if self._multipleExpand:
            self.setExpanded(idx, not entry.header.isExpanded())
        else:
            self.setCurrentIndex(idx)

    def _handleHeaderArrowKey(self, current: _ToolBoxHeader, key: int) -> bool:
        headers = [e.header for e in self._entries if e.header.isEnabled() and not e.header.isHidden()]
        if not headers or current not in headers:
            return False
        idx = headers.index(current)
        if key == Qt.Key_Up:
            target = headers[(idx - 1) % len(headers)]
        elif key == Qt.Key_Down:
            target = headers[(idx + 1) % len(headers)]
        elif key == Qt.Key_Home:
            target = headers[0]
        elif key == Qt.Key_End:
            target = headers[-1]
        else:
            return False
        target.setFocus(Qt.OtherFocusReason)
        return True
