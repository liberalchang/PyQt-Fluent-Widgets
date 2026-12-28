# coding:utf-8
"""Rounded tab bar and tab widget controls with synchronized switching and closing."""
from typing import Optional, Union
from uuid import uuid4

from PySide6.QtCore import Property, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QKeyEvent,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from ...common.color import autoFallbackThemeColor
from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIconBase, drawIcon
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    paint_focus_ring,
    subscribe_material_surface,
)
from ...common.router import qrouter
from ...common.style_sheet import isDarkTheme
from .tab_view import TabBar, TabCloseButtonDisplayMode, TabItem, TabWidget, checkIndex


class _RoundTabItem(TabItem):
    """Pill-styled rounded tab item with theme, disabled, and focus-ring states."""

    def _postInit(self):
        super()._postInit()
        self.borderRadius = 16
        self._isPillRadiusAuto = True
        self.setFixedHeight(36)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(getFont(designMetric("tabFontSize", widget=self, default=12)))
        self.closeButton.setFixedSize(22, 22)
        self.closeButton.setIconSize(QSize(10, 10))
        self.closeButton.setFocusPolicy(Qt.TabFocus)
        self.shadowEffect.setEnabled(False)
        subscribe_material_surface(self, self.update)

    def _effectiveRadius(self) -> float:
        if self._isPillRadiusAuto:
            return max(10.0, (self.height() - 4) / 2.0)
        return float(max(0, self.borderRadius))

    def setBorderRadius(self, radius: int):
        """Set explicit corner radius in logical pixels."""
        self._isPillRadiusAuto = False
        self.borderRadius = max(0, int(radius))
        self.update()

    def setShadowEnabled(self, isEnabled: bool):
        """Toggle subtle elevation shadow for selected rounded tab."""
        self.isShadowEnabled = bool(isEnabled)
        if hasattr(self, "shadowEffect"):
            self.shadowEffect.setEnabled(False)
        self.update()

    def setSelected(self, isSelected: bool):
        """Update selected state and keep close button visibility synchronized."""
        self.isSelected = bool(isSelected)
        if self.closeButtonDisplayMode == TabCloseButtonDisplayMode.ON_HOVER:
            self.closeButton.setVisible(self.isSelected or self.isHover)
        if self.isSelected:
            self.raise_()
        self.update()

    def resizeEvent(self, e):
        btn = self.closeButton
        btn.move(self.width() - 8 - btn.width(), int((self.height() - btn.height()) / 2))

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        bar = self._findTabBar()
        key = e.key()
        if bar is not None and key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End):
            bar._handleKeyboardMove(self, key)
            e.accept()
            return
        if bar is not None and key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            bar._activateItem(self)
            e.accept()
            return
        if bar is not None and key == Qt.Key_W and (e.modifiers() & Qt.ControlModifier):
            if bar.tabsClosable():
                idx = bar.items.index(self) if self in bar.items else -1
                if idx >= 0:
                    bar.tabCloseRequested.emit(idx)
                    e.accept()
                    return
        super().keyPressEvent(e)

    def _findTabBar(self) -> Optional["RoundTabBar"]:
        p = self.parentWidget()
        while p is not None:
            if isinstance(p, RoundTabBar):
                return p
            p = p.parentWidget()
        return None

    def _effectiveTextColor(self) -> QColor:
        if not self.isEnabled():
            return semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        if self.textColor is not None and self.textColor.isValid():
            return self.textColor
        if self.isSelected:
            return semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        return semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        r = self._effectiveRadius()
        rect = QRectF(self.rect()).adjusted(1.5, 2.0, -1.5, -2.0)

        enabled = self.isEnabled()
        if self.isSelected:
            spec = control_state_spec(
                self,
                SurfaceRole.CARD,
                hovered=self.isHover,
                pressed=self.isPressed,
                selected=True,
                disabled=not enabled,
            )
            if self._hasCustomSelectedBg:
                bg = self.darkSelectedBackgroundColor if spec.dark else self.lightSelectedBackgroundColor
            else:
                bg = spec.background
            accent = autoFallbackThemeColor(QColor(), QColor()) if not spec.accent.isValid() else spec.accent
            border_color = accent if (spec.highContrast or self.hasFocus()) else spec.border
            painter.setBrush(bg)
            painter.setPen(QPen(border_color, 1.5 if spec.highContrast else 1.0))
            painter.drawRoundedRect(rect, r, r)

            # subtle bottom pill accent bar for active tab clarity
            if enabled and not spec.highContrast:
                bar_w = max(16.0, min(28.0, rect.width() * 0.34))
                bar_rect = QRectF(
                    rect.center().x() - bar_w / 2.0,
                    rect.bottom() - 3.0,
                    bar_w,
                    2.2,
                )
                painter.setPen(Qt.NoPen)
                painter.setBrush(accent)
                painter.drawRoundedRect(bar_rect, 1.1, 1.1)
        elif enabled and (self.isPressed or self.isHover):
            spec = control_state_spec(
                self,
                SurfaceRole.NAV,
                hovered=self.isHover,
                pressed=self.isPressed,
                disabled=False,
            )
            painter.setBrush(spec.background)
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.drawRoundedRect(rect, r, r)
        else:
            # subtle translucent capsule track border in high-contrast or dark hoverable state
            if not enabled:
                painter.setOpacity(0.5)
            spec = control_state_spec(self, SurfaceRole.NAV, disabled=not enabled)
            painter.setBrush(Qt.NoBrush)
            if spec.highContrast:
                painter.setPen(QPen(spec.border, 1.0))
                painter.drawRoundedRect(rect, r, r)

        # draw icon
        has_icon = not self._icon.isNull() if isinstance(self._icon, QIcon) else bool(self._icon)
        if has_icon:
            if not self.isSelected and enabled:
                painter.setOpacity(0.75 if isDarkTheme() else 0.68)
            elif not enabled:
                painter.setOpacity(0.45)
            drawIcon(self._icon, painter, QRectF(12, (self.height() - 16) / 2.0, 16, 16))
            painter.setOpacity(1.0)

        # draw text
        self._drawRoundText(painter, has_icon)

        # draw keyboard focus ring
        if self.hasFocus() and enabled:
            painter.setOpacity(1.0)
            paint_focus_ring(painter, self, r)

    def _drawRoundText(self, painter: QPainter, has_icon: bool):
        left = 34 if has_icon else 14
        right_pad = 34 if self.closeButton.isVisible() else 14
        text_rect = QRectF(left, 0, max(0, self.width() - left - right_pad), self.height())
        color = self._effectiveTextColor()
        painter.setFont(self.font())
        tw = self.fontMetrics().horizontalAdvance(self.text())
        pen = QPen()
        if tw > text_rect.width() and text_rect.width() > 0:
            gradient = QLinearGradient(text_rect.x(), 0, text_rect.x() + tw, 0)
            gradient.setColorAt(0, color)
            gradient.setColorAt(max(0.0, (text_rect.width() - 12) / tw), color)
            gradient.setColorAt(min(1.0, text_rect.width() / tw), Qt.transparent)
            gradient.setColorAt(1, Qt.transparent)
            pen.setBrush(QBrush(gradient))
        else:
            pen.setColor(color)
        painter.setPen(pen)
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())


class RoundTabBar(TabBar):
    """Pill-shaped rounded tab bar with synchronized selection, closing, and keyboard navigation."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self._tabSpacing = 6
        self._tabRadius = 16
        self._autoCloseOnRequest = False
        self._isTabShadowEnabled = False

        self.setFixedHeight(48)
        self.itemLayout.setContentsMargins(6, 6, 6, 6)
        self.itemLayout.setSpacing(self._tabSpacing)
        self.hBoxLayout.setContentsMargins(0, 0, 4, 0)
        self.setTabMinimumWidth(72)
        self.setTabMaximumWidth(220)
        self.addButton.setFixedSize(30, 30)
        self.addButton.setIconSize(QSize(12, 12))
        self.addButton.setToolTip(self.tr("Add tab"))
        self.setAccessibleName("圆角标签栏")
        subscribe_material_surface(self, self.update)

    def tabBorderRadius(self) -> int:
        """Return corner radius in logical pixels for rounded tab items."""
        return self._tabRadius

    def setTabBorderRadius(self, radius: int):
        """Set explicit corner radius in logical pixels for all tab items."""
        self._tabRadius = max(0, int(radius))
        for item in self.items:
            item.setBorderRadius(self._tabRadius)
        self.update()

    def tabSpacing(self) -> int:
        """Return horizontal gap between tab items."""
        return self._tabSpacing

    def setTabSpacing(self, spacing: int):
        """Set horizontal gap between tab items."""
        self._tabSpacing = max(0, int(spacing))
        self.itemLayout.setSpacing(self._tabSpacing)
        self.update()

    def insertTab(
        self,
        index: int,
        routeKey: str,
        text: str,
        icon: Union[QIcon, str, FluentIconBase] = None,
        onClick=None,
    ):
        """Insert a rounded pill tab at the given position.

        Parameters
        ----------
        index: int
            Insert index, or -1 to append.
        routeKey: str
            Unique route key identifying the tab.
        text: str
            Display text of the tab.
        icon: QIcon | str | FluentIconBase, optional
            Optional leading icon.
        onClick: callable, optional
            Slot connected to item press.
        """
        if routeKey in self.itemMap:
            raise ValueError(f"The route key `{routeKey}` is duplicated.")

        if index < 0 or index > len(self.items):
            index = len(self.items)

        had_items = len(self.items) > 0
        if had_items and index <= self._currentIndex and self._currentIndex >= 0:
            self._currentIndex += 1

        item = _RoundTabItem(text, self.view, icon)
        item.setRouteKey(routeKey)
        item.setAccessibleName(text)
        if self._tabRadius != 16:
            item.setBorderRadius(self._tabRadius)

        w = self.tabMaximumWidth() if self.isScrollable() else self.tabMinimumWidth()
        item.setMinimumWidth(w)
        item.setMaximumWidth(self.tabMaximumWidth())
        item.setShadowEnabled(self.isTabShadowEnabled())
        item.setCloseButtonDisplayMode(self.closeButtonDisplayMode)
        if self.lightSelectedBackgroundColor != QColor(249, 249, 249) or self.darkSelectedBackgroundColor != QColor(40, 40, 40):
            item.setSelectedBackgroundColor(
                self.lightSelectedBackgroundColor, self.darkSelectedBackgroundColor
            )

        item.pressed.connect(self._onItemPressed)
        item.doubleClicked.connect(lambda _item=item: self._emitDoubleClick(_item))
        item.closed.connect(lambda _item=item: self._emitCloseRequest(_item))
        if onClick:
            item.pressed.connect(onClick)

        self.itemLayout.insertWidget(index, item, 1)
        self.items.insert(index, item)
        self.itemMap[routeKey] = item

        if not had_items:
            self._currentIndex = -1
            self.setCurrentIndex(0)
            self.currentChanged.emit(0)

        self.update()
        return item

    def _emitDoubleClick(self, item: TabItem):
        if item in self.items:
            self.tabBarDoubleClicked.emit(self.items.index(item))

    def _emitCloseRequest(self, item: TabItem):
        if item in self.items:
            self.tabCloseRequested.emit(self.items.index(item))

    def _onItemPressed(self):
        sender = self.sender()
        if sender in self.items:
            self._activateItem(sender)

    def _activateItem(self, item: TabItem):
        if not item.isEnabled() or item not in self.items:
            return
        index = self.items.index(item)
        self.tabBarClicked.emit(index)
        if index != self._currentIndex:
            self.setCurrentIndex(index)
            self.currentChanged.emit(index)

    def _handleKeyboardMove(self, current: TabItem, key: int):
        enabled_items = [it for it in self.items if it.isEnabled() and not it.isHidden()]
        if not enabled_items or current not in enabled_items:
            return
        idx = enabled_items.index(current)
        if key == Qt.Key_Left:
            target = enabled_items[(idx - 1) % len(enabled_items)]
        elif key == Qt.Key_Right:
            target = enabled_items[(idx + 1) % len(enabled_items)]
        elif key == Qt.Key_Home:
            target = enabled_items[0]
        elif key == Qt.Key_End:
            target = enabled_items[-1]
        else:
            return
        target.setFocus(Qt.OtherFocusReason)
        self._activateItem(target)
        self.ensureWidgetVisible(target)

    def setCurrentIndex(self, index: int):
        """Set active tab index safely, supporting -1 when empty."""
        if not self.items or index < 0:
            for item in self.items:
                item.setSelected(False)
            self._currentIndex = -1
            self.update()
            return

        if index >= len(self.items):
            return

        if index == self._currentIndex and self.items[index].isSelected:
            return

        for i, item in enumerate(self.items):
            item.setSelected(i == index)

        self._currentIndex = index
        self.update()

    def removeTab(self, index: int):
        """Remove tab at index and synchronize current selection and signal."""
        if not 0 <= index < len(self.items):
            return

        old_current = self._currentIndex
        item = self.items.pop(index)
        route_key = item.routeKey()
        self.itemMap.pop(route_key, None)
        self.itemLayout.removeWidget(item)
        qrouter.remove(route_key)
        item.hide()
        item.deleteLater()

        new_count = len(self.items)
        if new_count == 0:
            self._currentIndex = -1
            self.currentChanged.emit(-1)
        elif index < old_current:
            self._currentIndex = old_current - 1
            for i, it in enumerate(self.items):
                it.setSelected(i == self._currentIndex)
        elif index == old_current:
            new_index = min(index, new_count - 1)
            self._currentIndex = new_index
            for i, it in enumerate(self.items):
                it.setSelected(i == new_index)
            self.currentChanged.emit(new_index)

        self.update()

    @checkIndex(False)
    def isTabVisible(self, index: int) -> bool:
        """Return whether the tab at index is visible."""
        return not self.tabItem(index).isHidden()

    @checkIndex()
    def setTabVisible(self, index: int, isVisible: bool):
        """Set visibility of the tab at index and keep active tab valid."""
        item = self.tabItem(index)
        item.setVisible(bool(isVisible))

        if isVisible and self._currentIndex < 0:
            self.setCurrentIndex(index)
            self.currentChanged.emit(index)
        elif not isVisible and index == self._currentIndex:
            next_idx = next(
                (i for i, it in enumerate(self.items) if not it.isHidden() and it.isEnabled()),
                -1,
            )
            self.setCurrentIndex(next_idx)
            self.currentChanged.emit(next_idx)

    @checkIndex()
    def setTabText(self, index: int, text: str):
        """Set tab text and keep accessible name synchronized."""
        item = self.tabItem(index)
        item.setText(text)
        item.setAccessibleName(text)

    def clear(self):
        """Remove all tabs and emit currentChanged(-1) once if non-empty."""
        if not self.items:
            return
        while self.items:
            item = self.items.pop()
            route_key = item.routeKey()
            self.itemMap.pop(route_key, None)
            self.itemLayout.removeWidget(item)
            qrouter.remove(route_key)
            item.hide()
            item.deleteLater()
        self._currentIndex = -1
        self.currentChanged.emit(-1)
        self.update()

    def tabRect(self, index: int) -> QRect:
        """Return the geometry of the tab item inside the view."""
        if not 0 <= index < len(self.items):
            return QRect()
        return self.items[index].geometry()

    def _swapItem(self, index: int):
        if not 0 <= index < len(self.items) or not 0 <= self._currentIndex < len(self.items):
            return
        old_index = self._currentIndex
        swapped_item = self.tabItem(index)
        x = self.tabRect(old_index).x()
        self.items[old_index], self.items[index] = self.items[index], self.items[old_index]
        self._currentIndex = index
        swapped_item.slideTo(x)
        self.tabMoved.emit(old_index, index)

    def paintEvent(self, e):
        """Paint subtle rounded pill-strip background without harsh vertical dividers."""
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing)
        spec = control_state_spec(self, SurfaceRole.NAV, disabled=not self.isEnabled())
        bg = spec.background
        if bg.alpha() > 0:
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(
                QRectF(self.viewport().rect()).adjusted(2, 2, -2, -2),
                min(18.0, (self.height() - 4) / 2.0),
                min(18.0, (self.height() - 4) / 2.0),
            )

    tabRadius = Property(int, tabBorderRadius, setTabBorderRadius)
    tabSpacingPx = Property(int, tabSpacing, setTabSpacing)


class RoundTabWidget(TabWidget):
    """Tab widget pairing RoundTabBar with a QStackedWidget and full switch/close synchronization."""

    tabMoved = Signal(int, int)

    def __init__(self, parent=None, autoClose: bool = False):
        """Initialize RoundTabWidget.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        autoClose: bool, default False
            When True, clicking a tab close button removes the tab and its page automatically.
        """
        super().__init__(parent=parent)
        self._autoClose = bool(autoClose)
        self.setTabBar(RoundTabBar(self))
        self.vBoxLayout.setSpacing(6)
        self.setAccessibleName("圆角标签页")

    def isAutoCloseEnabled(self) -> bool:
        """Return whether tabCloseRequested automatically removes the tab and page."""
        return self._autoClose

    def setAutoCloseEnabled(self, enabled: bool):
        """Enable or disable automatic removal when a tab close button is clicked."""
        self._autoClose = bool(enabled)

    def insertTab(
        self,
        index: int,
        widget: QWidget,
        label: str,
        icon: Union[QIcon, str, FluentIconBase] = None,
        routeKey: str = None,
    ) -> int:
        """Insert a page and matching rounded tab at index, keeping stack and tab bar synchronized."""
        if self.stackedWidget.indexOf(widget) >= 0:
            return -1

        count = self.stackedWidget.count()
        if index < 0 or index > count:
            index = count

        route_key = routeKey or uuid4().hex
        # Reject duplicates before reparenting the page or changing the stack.
        if route_key in self.tabBar.itemMap:
            raise ValueError(f"Duplicate tab route key: {route_key}")
        widget.setProperty("routeKey", route_key)

        self.stackedWidget.insertWidget(index, widget)
        self.tabBar.insertTab(index, route_key, label, icon)

        # Ensure stacked widget matches active tab after insertion
        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)

        return self.stackedWidget.indexOf(widget)

    def removeTab(self, index: int):
        """Remove tab and page at index, synchronizing current index between bar and stack."""
        if not 0 <= index < self.stackedWidget.count():
            return

        page = self.stackedWidget.widget(index)
        self.stackedWidget.removeWidget(page)
        self.tabBar.removeTab(index)

        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)

    def closeTab(self, index: int):
        """Close the tab at index via removeTab."""
        self.removeTab(index)

    def clear(self):
        """Remove all tabs and pages without deleting page widgets."""
        while self.stackedWidget.count() > 0:
            self.stackedWidget.removeWidget(self.stackedWidget.widget(0))
        self.tabBar.clear()

    def setCurrentIndex(self, index: int):
        """Set active tab and page index safely."""
        if not 0 <= index < self.stackedWidget.count():
            if index == -1 and self.stackedWidget.count() == 0:
                self.tabBar.setCurrentIndex(-1)
            return
        changed = index != self.stackedWidget.currentIndex()
        self.tabBar.blockSignals(True)
        self.tabBar.setCurrentIndex(index)
        self.tabBar.blockSignals(False)
        self.stackedWidget.setCurrentIndex(index)
        if changed:
            self.currentChanged.emit(index)

    def setTabBorderRadius(self, radius: int):
        """Set corner radius on the inner RoundTabBar."""
        if isinstance(self.tabBar, RoundTabBar):
            self.tabBar.setTabBorderRadius(radius)

    def tabBorderRadius(self) -> int:
        """Return corner radius of the inner RoundTabBar."""
        return self.tabBar.tabBorderRadius() if isinstance(self.tabBar, RoundTabBar) else 0

    def _connectTabBarSignalToSlot(self):
        self.tabBar.tabCloseRequested.connect(self._onTabCloseRequested)
        self.tabBar.tabBarClicked.connect(self.tabBarClicked)
        self.tabBar.tabBarDoubleClicked.connect(self.tabBarDoubleClicked)
        self.tabBar.tabAddRequested.connect(self.tabAddRequested)
        self.tabBar.currentChanged.connect(self._onCurrentTabChanged)
        self.tabBar.tabMoved.connect(self._onTabMoved)

    def _onTabCloseRequested(self, index: int):
        page = self.stackedWidget.widget(index)
        self.tabCloseRequested.emit(index)
        # A consumer may already have removed or moved the requested page.
        if self._autoClose and page is not None:
            self.removeTab(self.stackedWidget.indexOf(page))

    def _onTabMoved(self, fromIndex: int, toIndex: int):
        widget = self.stackedWidget.widget(fromIndex)
        if widget is None:
            return
        self.stackedWidget.removeWidget(widget)
        self.stackedWidget.insertWidget(toIndex, widget)
        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)
        self.tabMoved.emit(fromIndex, toIndex)

    def _onCurrentTabChanged(self, index: int):
        if 0 <= index < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(index)
        self.currentChanged.emit(index)
