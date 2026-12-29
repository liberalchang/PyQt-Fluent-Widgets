# coding:utf-8
"""Filled vertical navigation bar variants matching Fluent and Microsoft Store styles."""
from typing import Optional, Union

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...common.color import autoFallbackThemeColor
from ...common.design_tokens import SemanticColor, semanticColor
from ...common.icon import FluentIconBase, drawIcon
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    paint_focus_ring,
    subscribe_material_surface,
)
from ..navigation.navigation_bar import NavigationBar, NavigationBarPushButton
from ..navigation.navigation_panel import NavigationItemPosition
from ._m3_utils import blendColors


def _resolve_accent(widget: QWidget, light: QColor, dark: QColor) -> QColor:
    if light.isValid() or dark.isValid():
        return autoFallbackThemeColor(light, dark)
    return semanticColor(SemanticColor.ACCENT, widget=widget)


class _FilledNavButtonBase(NavigationBarPushButton):
    """Base button for filled navigation bar items with keyboard & focus support."""

    def __init__(self, icon, text: str, isSelectable: bool, selectedIcon=None, parent=None):
        super().__init__(icon, text, isSelectable, selectedIcon, parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(text)

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.click()
            e.accept()
            return
        if e.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
            bar = self.parentWidget()
            while bar is not None and not isinstance(bar, NavigationBar):
                bar = bar.parentWidget()
            if bar is not None and hasattr(bar, "_handleArrowKey"):
                if bar._handleArrowKey(self, e.key()):
                    e.accept()
                    return
        super().keyPressEvent(e)


class _FilledNavigationBarButton(_FilledNavButtonBase):
    """Filled pill button for FilledNavigationBar with solid accent selected fill."""

    def __init__(self, icon, text: str, isSelectable: bool, selectedIcon=None, parent=None):
        super().__init__(icon, text, isSelectable, selectedIcon, parent)
        self.setFixedSize(68, 56)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        enabled = self.isEnabled()
        selected = self.isSelected or self.isAboutSelected
        accent = _resolve_accent(self, self.lightSelectedColor, self.darkSelectedColor)
        spec = control_state_spec(
            self,
            SurfaceRole.NAV,
            hovered=self.isEnter,
            pressed=self.isPressed,
            selected=selected,
            disabled=not enabled,
        )
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)

        if selected:
            fill = QColor(accent)
            if self.isPressed:
                fill = blendColors(accent, QColor(0, 0, 0, 255), 0.14)
            elif self.isEnter:
                fill = blendColors(accent, QColor(255, 255, 255, 255), 0.10)
            if not enabled:
                fill = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(rect, 8, 8)
            fg = (
                semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
                if enabled
                else semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
            )
        elif self.isPressed or self.isEnter:
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.setBrush(spec.background)
            painter.drawRoundedRect(rect, 8, 8)
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        else:
            fg = semanticColor(
                SemanticColor.TEXT_SECONDARY if enabled else SemanticColor.TEXT_DISABLED,
                widget=self,
            )

        # Draw icon
        icon_rect = QRectF((self.width() - 20) / 2.0, 10, 20, 20)
        icon_to_draw = self._selectedIcon or self._icon if selected else self._icon
        if not enabled:
            painter.setOpacity(0.45)
        if isinstance(icon_to_draw, FluentIconBase):
            try:
                icon_to_draw.render(painter, icon_rect, fill=fg.name())
            except Exception:
                drawIcon(icon_to_draw, painter, icon_rect)
        else:
            drawIcon(icon_to_draw, painter, icon_rect)
        painter.setOpacity(1.0)

        # Draw text
        if not (selected and not self._isSelectedTextVisible):
            painter.setPen(fg)
            painter.setFont(self.font())
            text_rect = QRect(2, 32, self.width() - 4, 22)
            painter.drawText(text_rect, Qt.AlignCenter, self.text())

        if self.hasFocus() and enabled:
            paint_focus_ring(painter, self, 8.0)


class _FilledMSNavigationBarButton(_FilledNavButtonBase):
    """Microsoft Store style filled button with accent capsule wrapping the icon."""

    def __init__(self, icon, text: str, isSelectable: bool, selectedIcon=None, parent=None):
        super().__init__(icon, text, isSelectable, selectedIcon, parent)
        self.setFixedSize(64, 58)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        enabled = self.isEnabled()
        selected = self.isSelected or self.isAboutSelected
        accent = _resolve_accent(self, self.lightSelectedColor, self.darkSelectedColor)
        spec = control_state_spec(
            self,
            SurfaceRole.NAV,
            hovered=self.isEnter,
            pressed=self.isPressed,
            selected=selected,
            disabled=not enabled,
        )

        # Hover backdrop on whole item
        if not selected and enabled and (self.isPressed or self.isEnter):
            painter.setPen(Qt.NoPen)
            painter.setBrush(spec.background)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 6, 6)

        # Filled capsule behind icon (signature MS Store filled look)
        pill_rect = QRectF((self.width() - 44) / 2.0, 8, 44, 26)
        if selected:
            fill = QColor(accent)
            if self.isPressed:
                fill = blendColors(accent, QColor(0, 0, 0, 255), 0.14)
            elif self.isEnter:
                fill = blendColors(accent, QColor(255, 255, 255, 255), 0.08)
            if not enabled:
                fill = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(pill_rect, 13, 13)
            icon_fg = (
                semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
                if enabled
                else semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
            )
            text_fg = accent if enabled else semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        else:
            icon_fg = semanticColor(
                SemanticColor.TEXT_SECONDARY if enabled else SemanticColor.TEXT_DISABLED,
                widget=self,
            )
            text_fg = icon_fg

        icon_rect = QRectF((self.width() - 18) / 2.0, 12, 18, 18)
        icon_to_draw = self._selectedIcon or self._icon if selected else self._icon
        if not enabled:
            painter.setOpacity(0.45)
        if isinstance(icon_to_draw, FluentIconBase):
            try:
                icon_to_draw.render(painter, icon_rect, fill=icon_fg.name())
            except Exception:
                drawIcon(icon_to_draw, painter, icon_rect)
        else:
            drawIcon(icon_to_draw, painter, icon_rect)
        painter.setOpacity(1.0)

        if not (selected and not self._isSelectedTextVisible):
            painter.setPen(text_fg)
            painter.setFont(self.font())
            painter.drawText(QRect(0, 35, self.width(), 20), Qt.AlignCenter, self.text())

        if self.hasFocus() and enabled:
            paint_focus_ring(painter, self, 6.0)


class _FilledNavigationBarBase(NavigationBar):
    """Shared base for filled navigation bars with filled surface background and keyboard navigation."""

    _BUTTON_CLS = _FilledNavigationBarButton

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self.setIndicatorAnimationEnabled(False)
        self.setMinimumWidth(72)
        self.scrollArea.setFocusPolicy(Qt.NoFocus)
        self.scrollWidget.setFocusPolicy(Qt.NoFocus)
        subscribe_material_surface(self, self.update)

    def removeWidget(self, routeKey: str):
        """Remove widget safely and clear current route key if it was active."""
        if routeKey not in self.items:
            return
        widget = self.items.pop(routeKey)
        if self._currentRouteKey == routeKey:
            self._currentRouteKey = None
        widget.setParent(None)
        widget.deleteLater()
        self.history.remove(routeKey)
        if self._currentRouteKey is None and self.items:
            next_key = next(iter(self.items))
            self.setCurrentItem(next_key)

    def insertItem(
        self,
        index: int,
        routeKey: str,
        icon: Union[str, QIcon, FluentIconBase],
        text: str,
        onClick=None,
        selectable: bool = True,
        selectedIcon=None,
        position: NavigationItemPosition = NavigationItemPosition.TOP,
    ):
        """Insert a filled navigation item at index."""
        if routeKey in self.items:
            return None

        w = self._BUTTON_CLS(icon, text, selectable, selectedIcon, self)
        w.setSelectedColor(self.lightSelectedColor, self.darkSelectedColor)
        w.setSelectedTextVisible(self.isSelectedTextVisible())
        self.insertWidget(index, routeKey, w, onClick, position)
        return w

    def _orderedFocusableButtons(self):
        ordered = []
        for layout in (self.topLayout, self.scrollLayout, self.bottomLayout):
            for i in range(layout.count()):
                w = layout.itemAt(i).widget()
                if isinstance(w, NavigationBarPushButton) and w.isEnabled() and not w.isHidden():
                    ordered.append(w)
        return ordered

    def _handleArrowKey(self, current: NavigationBarPushButton, key: int) -> bool:
        ordered = self._orderedFocusableButtons()
        if not ordered or current not in ordered:
            return False
        idx = ordered.index(current)
        if key == Qt.Key_Up:
            target = ordered[(idx - 1) % len(ordered)]
        elif key == Qt.Key_Down:
            target = ordered[(idx + 1) % len(ordered)]
        elif key == Qt.Key_Home:
            target = ordered[0]
        elif key == Qt.Key_End:
            target = ordered[-1]
        else:
            return False
        target.setFocus(Qt.OtherFocusReason)
        if self.scrollWidget.isAncestorOf(target):
            self.scrollArea.ensureWidgetVisible(target)
        return True

    def paintEvent(self, e):
        painter = QPainter(self)
        spec = control_state_spec(self, SurfaceRole.NAV, disabled=not self.isEnabled())
        painter.fillRect(self.rect(), spec.background)
        painter.setPen(QPen(spec.border, 1))
        painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())


class FilledNavigationBar(_FilledNavigationBarBase):
    """Vertical navigation bar with solid accent-filled rounded item highlights."""

    _BUTTON_CLS = _FilledNavigationBarButton

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """Initialize FilledNavigationBar."""
        super().__init__(parent=parent)
        self.setAccessibleName("填充导航栏")


class FilledMSNavigationBar(_FilledNavigationBarBase):
    """Microsoft Store style vertical navigation bar with filled icon capsules."""

    _BUTTON_CLS = _FilledMSNavigationBarButton

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """Initialize FilledMSNavigationBar."""
        super().__init__(parent=parent)
        self.setMinimumWidth(68)
        self.setAccessibleName("填充微软商店样式导航栏")
