# coding:utf-8
"""Fluent window variants: GuideWindow, Filled*FluentWindow, and FluentMainWindow."""
from typing import List, Optional, Union

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.color import autoFallbackThemeColor
from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIconBase, drawIcon
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ...common.router import qrouter
from ...window.fluent_window import (
    FluentTitleBar,
    FluentWidget,
    FluentWindow,
    MSFluentWindow,
    SplitFluentWindow,
    TopNavigationFluentWindow,
)
from ..navigation.navigation_panel import NavigationItemPosition
from ..navigation.navigation_widget import NavigationTreeItem, NavigationTreeWidget
from ._m3_utils import blendColors
from .button import PrimaryPushButton, PushButton
from .command_bar import CommandBar
from .menu_bar import MenuBar
from .status_bar import StatusBar
from .views_navigation import FilledMSNavigationBar


class _FilledNavigationTreeItem(NavigationTreeItem):
    """Tree item painting a solid accent capsule when selected."""

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        painter.setPen(Qt.NoPen)

        enabled = self.isEnabled()
        if not enabled:
            painter.setOpacity(0.45)

        m = self._margins()
        pl, pr = m.left(), m.right()
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        selected = self._canDrawIndicator()
        hovered = (self.isEnter or self.isAboutSelected) and enabled

        spec = control_state_spec(
            self,
            SurfaceRole.NAV,
            hovered=self.isEnter,
            pressed=self.isPressed,
            selected=selected,
            disabled=not enabled,
        )
        accent = (
            autoFallbackThemeColor(self.lightIndicatorColor, self.darkIndicatorColor)
            if (self.lightIndicatorColor.isValid() or self.darkIndicatorColor.isValid())
            else spec.accent
        )

        if selected:
            fill = QColor(accent)
            if self.isPressed:
                fill = blendColors(accent, QColor(0, 0, 0, 255), 0.14)
            elif self.isEnter:
                fill = blendColors(accent, QColor(255, 255, 255, 255), 0.08)
            painter.setBrush(fill)
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.drawRoundedRect(rect, 6, 6)
            fg = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
        elif hovered or self.isPressed:
            painter.setBrush(spec.background)
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.drawRoundedRect(rect, 6, 6)
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        else:
            fg = self.textColor()

        icon_rect = QRectF(11.5 + pl, (self.height() - 16) / 2.0, 16, 16)
        if isinstance(self._icon, FluentIconBase):
            try:
                self._icon.render(painter, icon_rect, fill=fg.name())
            except Exception:
                drawIcon(self._icon, painter, icon_rect)
        else:
            drawIcon(self._icon, painter, icon_rect)

        if not self.isCompacted:
            painter.setFont(self.font())
            painter.setPen(fg)
            left = 44 + pl if not self.icon().isNull() else pl + 16
            painter.drawText(
                QRectF(left, 0, max(0.0, self.width() - 13 - left - pr), self.height()),
                Qt.AlignVCenter | Qt.AlignLeft,
                self.text(),
            )

        if self.hasFocus() and enabled:
            paint_focus_ring(painter, self, 6.0)

        self._drawDropDownArrow()


class _FilledNavigationTreeWidget(NavigationTreeWidget):
    """NavigationTreeWidget using _FilledNavigationTreeItem for accent-filled selection."""

    def __init__(self, icon, text: str, isSelectable: bool, parent=None):
        super().__init__(icon, text, isSelectable, parent)
        old_item = self.itemWidget
        self.vBoxLayout.removeWidget(old_item)
        old_item.deleteLater()
        self.itemWidget = _FilledNavigationTreeItem(icon, text, isSelectable, self)
        self.itemWidget.itemClicked.connect(self._onClicked)
        self.itemWidget._contentWidthChanged.connect(self._contentWidthChanged)
        self.vBoxLayout.insertWidget(0, self.itemWidget, 0, Qt.AlignTop)


class _FilledSidebarMixin:
    """Shared mixin adding accent-filled navigation items to sidebar Fluent windows."""

    def _initFilledSidebar(self):
        if hasattr(self, "navigationInterface") and hasattr(self.navigationInterface, "panel"):
            self.navigationInterface.panel.setProperty("filledSidebar", True)
        subscribe_material_surface(self, self._applyFilledSidebarStyle)
        self._applyFilledSidebarStyle()

    def _applyFilledSidebarStyle(self):
        if hasattr(self, "navigationInterface") and hasattr(self.navigationInterface, "panel"):
            panel = self.navigationInterface.panel
            if not panel.property("filledSidebar"):
                panel.setProperty("filledSidebar", True)
            panel.update()

    def addSubInterface(
        self,
        interface: QWidget,
        icon: Union[FluentIconBase, QIcon, str],
        text: str,
        position: NavigationItemPosition = NavigationItemPosition.TOP,
        parent=None,
        isTransparent: bool = False,
    ) -> NavigationTreeWidget:
        """Add a sub-interface page with an accent-filled navigation tree item."""
        if not interface.objectName():
            raise ValueError("The object name of `interface` can't be empty string.")

        parent_route_key = parent
        if parent and isinstance(parent, QWidget):
            parent_route_key = parent.objectName()
            if not parent_route_key:
                raise ValueError("The object name of `parent` can't be empty string.")

        interface.setProperty("isStackedTransparent", isTransparent)
        self.stackedWidget.addWidget(interface)

        route_key = interface.objectName()
        item = _FilledNavigationTreeWidget(icon, text, True, self.navigationInterface.panel)
        self.navigationInterface.addWidget(
            routeKey=route_key,
            widget=item,
            onClick=lambda _checked=False, w=interface: self.switchTo(w),
            position=position,
            tooltip=text,
            parentRouteKey=parent_route_key,
        )

        if self.stackedWidget.count() == 1:
            self.stackedWidget.currentChanged.connect(self._onCurrentInterfaceChanged)
            self.navigationInterface.setCurrentItem(route_key)
            qrouter.setDefaultRouteKey(self.stackedWidget, route_key)

        self._updateStackedBackground()
        return item


class FilledFluentWindow(_FilledSidebarMixin, FluentWindow):
    """FluentWindow variant with a filled sidebar surface and solid accent active items."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        showReturnButton: bool = True,
        autoResizeNavigation: bool = False,
        autoExpandWidth: bool = False,
        autoDetectContentMinimumWidth: bool = False,
    ):
        """Initialize FilledFluentWindow."""
        super().__init__(
            parent=parent,
            showReturnButton=showReturnButton,
            autoResizeNavigation=autoResizeNavigation,
            autoExpandWidth=autoExpandWidth,
            autoDetectContentMinimumWidth=autoDetectContentMinimumWidth,
        )
        self._initFilledSidebar()


class FilledSplitFluentWindow(_FilledSidebarMixin, SplitFluentWindow):
    """SplitFluentWindow variant with a filled sidebar surface and solid accent active items."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        autoResizeNavigation: bool = False,
        autoExpandWidth: bool = False,
        autoDetectContentMinimumWidth: bool = False,
    ):
        """Initialize FilledSplitFluentWindow."""
        super().__init__(
            parent=parent,
            autoResizeNavigation=autoResizeNavigation,
            autoExpandWidth=autoExpandWidth,
            autoDetectContentMinimumWidth=autoDetectContentMinimumWidth,
        )
        self._initFilledSidebar()


class FilledMSFluentWindow(MSFluentWindow):
    """MSFluentWindow variant using FilledMSNavigationBar for filled icon capsules."""

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize FilledMSFluentWindow."""
        super().__init__(parent=parent)
        old_nav = self.navigationInterface
        self.hBoxLayout.removeWidget(old_nav)
        old_nav.hide()
        old_nav.deleteLater()

        self.navigationInterface = FilledMSNavigationBar(self)
        self.hBoxLayout.insertWidget(0, self.navigationInterface)
        self.titleBar.raise_()


class GuideWindow(TopNavigationFluentWindow):
    """Top-navigation guided window with step indicator and Prev/Next/Finish controls."""

    stepChanged = Signal(int)
    finished = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        showReturnButton: bool = False,
        *,
        prevText: str = "上一步",
        nextText: str = "下一步",
        finishText: str = "完成",
    ):
        """Initialize GuideWindow.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        showReturnButton: bool, default False
            Whether to show the back button in the top navigation bar.
        prevText: str, default "上一步"
            Label for the previous step button.
        nextText: str, default "下一步"
            Label for the next step button.
        finishText: str, default "完成"
            Label shown on the primary button on the final step.
        """
        self._prevText = prevText
        self._nextText = nextText
        self._finishText = finishText
        self._routeOrder: List[str] = []
        super().__init__(parent=parent, showReturnButton=showReturnButton)

        self.navigationBar.setIndicatorAnimationEnabled(False)

        self.footerBar = QFrame(self)
        self.footerLayout = QHBoxLayout(self.footerBar)
        self.footerLayout.setContentsMargins(20, 10, 20, 12)
        self.footerLayout.setSpacing(10)

        self.stepLabel = QLabel("", self.footerBar)
        self.stepLabel.setFont(getFont(designMetric("captionFontSize", widget=self, default=12)))
        self.prevButton = PushButton(prevText, self.footerBar)
        self.nextButton = PrimaryPushButton(nextText, self.footerBar)
        self.prevButton.setMinimumWidth(90)
        self.nextButton.setMinimumWidth(90)

        self.prevButton.clicked.connect(self.previousStep)
        self.nextButton.clicked.connect(self._onNextOrFinish)

        self.footerLayout.addWidget(self.stepLabel, 1, Qt.AlignVCenter | Qt.AlignLeft)
        self.footerLayout.addWidget(self.prevButton, 0)
        self.footerLayout.addWidget(self.nextButton, 0)
        self.vBoxLayout.addWidget(self.footerBar, 0)

        self.stackedWidget.currentChanged.connect(self._onStepStackChanged)
        subscribe_material_surface(self, self._applyFooterStyle)
        self._applyFooterStyle()
        self._syncStepControls()

    def _applyFooterStyle(self):
        spec = surface_spec(self, SurfaceRole.NAV, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()})"
        )
        bg_rgba = (
            f"rgba({spec.background.red()}, {spec.background.green()}, "
            f"{spec.background.blue()}, {spec.background.alpha()})"
        )
        self.footerBar.setStyleSheet(
            f"QFrame {{ background-color: {bg_rgba}; border-top: 1px solid {border_rgba}; }}"
        )
        pal = self.stepLabel.palette()
        pal.setColor(self.stepLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.stepLabel.setPalette(pal)

    def addStep(
        self,
        interface: QWidget,
        icon: Union[FluentIconBase, QIcon, str],
        text: str,
        selectedIcon=None,
        position: NavigationItemPosition = NavigationItemPosition.SCROLL,
        isTransparent: bool = False,
    ):
        """Alias for ``addSubInterface`` tailored for guided step workflows."""
        return self.addSubInterface(
            interface, icon, text, selectedIcon=selectedIcon, position=position, isTransparent=isTransparent
        )

    def addSubInterface(
        self,
        interface: QWidget,
        icon: Union[FluentIconBase, QIcon, str],
        text: str,
        selectedIcon=None,
        position: NavigationItemPosition = NavigationItemPosition.SCROLL,
        isTransparent: bool = False,
    ):
        """Register a step page and synchronize footer controls."""
        item = super().addSubInterface(
            interface, icon, text, selectedIcon=selectedIcon, position=position, isTransparent=isTransparent
        )
        self._routeOrder.append(interface.objectName())
        self._syncStepControls()
        return item

    def removeInterface(self, interface: QWidget, isDelete: bool = False):
        """Remove a step page and synchronize footer controls."""
        key = interface.objectName()
        if key in self._routeOrder:
            self._routeOrder.remove(key)
        super().removeInterface(interface, isDelete=isDelete)
        self._syncStepControls()

    def currentIndex(self) -> int:
        """Return zero-based index of the current step, or -1 if empty."""
        return self.stackedWidget.currentIndex()

    def setCurrentIndex(self, index: int):
        """Jump to step at index."""
        if 0 <= index < self.stackedWidget.count():
            self.switchTo(self.stackedWidget.widget(index))

    def stepCount(self) -> int:
        """Return total number of registered steps."""
        return self.stackedWidget.count()

    def nextStep(self) -> bool:
        """Advance to the next step. Returns True if moved."""
        idx = self.currentIndex()
        if 0 <= idx < self.stepCount() - 1:
            self.setCurrentIndex(idx + 1)
            return True
        return False

    def previousStep(self) -> bool:
        """Return to the previous step. Returns True if moved."""
        idx = self.currentIndex()
        if idx > 0:
            self.setCurrentIndex(idx - 1)
            return True
        return False

    def finish(self):
        """Emit the ``finished`` signal indicating guide completion."""
        self.finished.emit()

    def _onNextOrFinish(self):
        if not self.nextStep():
            self.finish()

    def _onStepStackChanged(self, index: int):
        self._syncStepControls()
        self.stepChanged.emit(index)

    def _syncStepControls(self):
        total = self.stepCount()
        idx = self.currentIndex()
        if total <= 0 or idx < 0:
            self.stepLabel.setText("")
            self.prevButton.setEnabled(False)
            self.nextButton.setEnabled(False)
            self.nextButton.setText(self._nextText)
            return
        self.stepLabel.setText(f"步骤 {idx + 1} / {total}")
        self.prevButton.setEnabled(idx > 0)
        self.nextButton.setEnabled(True)
        self.nextButton.setText(self._finishText if idx == total - 1 else self._nextText)


class FluentMainWindow(FluentWidget):
    """Fluent desktop main window with integrated MenuBar, ToolBar area, CentralWidget, and StatusBar."""

    statusMessageChanged = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize FluentMainWindow with empty menu, toolbar, central, and status areas."""
        super().__init__(parent=parent)
        self.setTitleBar(FluentTitleBar(self))
        self.titleBar.setReturnButtonVisible(False)

        self._centralWidget: Optional[QWidget] = None
        self._toolBars: List[CommandBar] = []

        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(0, 48, 0, 0)
        self._rootLayout.setSpacing(0)

        # MenuBar row
        self._menuBarContainer = QFrame(self)
        self._menuBarLayout = QHBoxLayout(self._menuBarContainer)
        self._menuBarLayout.setContentsMargins(8, 2, 8, 2)
        self._menuBarLayout.setSpacing(0)
        self._menuBar = MenuBar(self._menuBarContainer)
        self._menuBarLayout.addWidget(self._menuBar)
        self._menuBarContainer.hide()

        # ToolBar row (supports one or more CommandBar instances)
        self._toolBarContainer = QFrame(self)
        self._toolBarLayout = QHBoxLayout(self._toolBarContainer)
        self._toolBarLayout.setContentsMargins(8, 4, 8, 4)
        self._toolBarLayout.setSpacing(8)
        self._toolBarLayout.addStretch(1)
        self._toolBarContainer.hide()

        # Central content slot
        self._centralContainer = QWidget(self)
        self._centralLayout = QVBoxLayout(self._centralContainer)
        self._centralLayout.setContentsMargins(0, 0, 0, 0)
        self._centralLayout.setSpacing(0)
        self._centralContainer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Status bar
        self._statusBar = StatusBar(self)
        self._statusBar.messageChanged.connect(self.statusMessageChanged)

        self._rootLayout.addWidget(self._menuBarContainer, 0)
        self._rootLayout.addWidget(self._toolBarContainer, 0)
        self._rootLayout.addWidget(self._centralContainer, 1)
        self._rootLayout.addWidget(self._statusBar, 0)

        self.titleBar.raise_()
        subscribe_material_surface(self, self._applyChromeStyles)
        self._applyChromeStyles()

    def _applyChromeStyles(self):
        spec = surface_spec(self, SurfaceRole.NAV, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()})"
        )
        bg_rgba = (
            f"rgba({spec.background.red()}, {spec.background.green()}, "
            f"{spec.background.blue()}, {spec.background.alpha()})"
        )
        self._menuBarContainer.setStyleSheet(
            f"QFrame {{ background-color: {bg_rgba}; border-bottom: 1px solid {border_rgba}; }}"
        )
        self._toolBarContainer.setStyleSheet(
            f"QFrame {{ background-color: {bg_rgba}; border-bottom: 1px solid {border_rgba}; }}"
        )

    # ------------------------------------------------------------------
    # Menu bar API
    # ------------------------------------------------------------------
    def menuBar(self) -> MenuBar:
        """Return the window's MenuBar instance."""
        return self._menuBar

    def setMenuBar(self, menuBar: MenuBar):
        """Replace the window's MenuBar instance."""
        if menuBar is self._menuBar or menuBar is None:
            return
        self._menuBarLayout.removeWidget(self._menuBar)
        self._menuBar.deleteLater()
        self._menuBar = menuBar
        menuBar.setParent(self._menuBarContainer)
        self._menuBarLayout.addWidget(menuBar)
        self._menuBarContainer.setVisible(menuBar.count() > 0)

    def addMenu(self, text: str, icon: Union[QIcon, FluentIconBase, str] = None):
        """Convenience method to add a menu and automatically reveal the menu bar."""
        menu = self._menuBar.addMenu(text, icon)
        self._menuBarContainer.show()
        return menu

    def setMenuBarVisible(self, visible: bool):
        """Explicitly show or hide the menu bar strip."""
        self._menuBarContainer.setVisible(bool(visible))

    # ------------------------------------------------------------------
    # Tool bar API
    # ------------------------------------------------------------------
    def addToolBar(self, titleOrBar: Union[str, CommandBar] = "") -> CommandBar:
        """Add a CommandBar toolbar to the toolbar row and return it."""
        if isinstance(titleOrBar, CommandBar):
            bar = titleOrBar
            bar.setParent(self._toolBarContainer)
        else:
            bar = CommandBar(self._toolBarContainer)
            if titleOrBar:
                bar.setObjectName(str(titleOrBar))
                bar.setAccessibleName(str(titleOrBar))
        insert_pos = max(0, self._toolBarLayout.count() - 1)
        self._toolBarLayout.insertWidget(insert_pos, bar)
        self._toolBars.append(bar)
        bar.show()
        self._toolBarContainer.show()
        return bar

    def removeToolBar(self, bar: CommandBar):
        """Remove a toolbar from the toolbar row."""
        if bar not in self._toolBars:
            return
        self._toolBars.remove(bar)
        self._toolBarLayout.removeWidget(bar)
        bar.hide()
        bar.setParent(None)
        if not self._toolBars:
            self._toolBarContainer.hide()

    def toolBars(self) -> List[CommandBar]:
        """Return a copy of registered toolbars."""
        return list(self._toolBars)

    def toolBar(self, index: int = 0) -> Optional[CommandBar]:
        """Return toolbar at index, or None."""
        if 0 <= index < len(self._toolBars):
            return self._toolBars[index]
        return None

    def setToolBarAreaVisible(self, visible: bool):
        """Explicitly show or hide the toolbar row."""
        self._toolBarContainer.setVisible(bool(visible))

    # ------------------------------------------------------------------
    # Central widget API
    # ------------------------------------------------------------------
    def centralWidget(self) -> Optional[QWidget]:
        """Return the current central widget, or None."""
        return self._centralWidget

    def setCentralWidget(self, widget: Optional[QWidget]):
        """Set or replace the central content widget."""
        if widget is self._centralWidget:
            return
        if self._centralWidget is not None:
            self._centralLayout.removeWidget(self._centralWidget)
            self._centralWidget.setParent(None)
        self._centralWidget = widget
        if widget is not None:
            widget.setParent(self._centralContainer)
            self._centralLayout.addWidget(widget)
            widget.show()

    def takeCentralWidget(self) -> Optional[QWidget]:
        """Detach and return the current central widget without deleting it."""
        w = self._centralWidget
        if w is not None:
            self._centralLayout.removeWidget(w)
            w.setParent(None)
            self._centralWidget = None
        return w

    # ------------------------------------------------------------------
    # Status bar API
    # ------------------------------------------------------------------
    def statusBar(self) -> StatusBar:
        """Return the window's StatusBar instance."""
        return self._statusBar

    def setStatusBar(self, statusBar: StatusBar):
        """Replace the window's StatusBar instance."""
        if statusBar is self._statusBar or statusBar is None:
            return
        try:
            self._statusBar.messageChanged.disconnect(self.statusMessageChanged)
        except (RuntimeError, TypeError):
            pass
        self._rootLayout.removeWidget(self._statusBar)
        self._statusBar.deleteLater()
        self._statusBar = statusBar
        statusBar.setParent(self)
        statusBar.messageChanged.connect(self.statusMessageChanged)
        self._rootLayout.addWidget(statusBar, 0)

    def showStatusMessage(self, message: str, timeout: int = 0):
        """Display a message on the status bar with optional timeout (ms)."""
        self._statusBar.showMessage(message, timeout)
