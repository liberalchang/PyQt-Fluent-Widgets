# coding:utf-8
from typing import Callable, Optional, Union

from PySide6.QtCore import Qt, QEvent, Signal
from PySide6.QtGui import QResizeEvent, QIcon
from PySide6.QtWidgets import QWidget

from .navigation_panel import NavigationPanel, NavigationItemPosition, NavigationWidget, NavigationDisplayMode
from .navigation_widget import NavigationTreeWidget, NavigationUserCard
from ...common.icon import FluentIconBase


class NavigationInterface(QWidget):
    """ Navigation interface """

    displayModeChanged = Signal(NavigationDisplayMode)

    def __init__(self, parent: Optional[QWidget] = None, showMenuButton: bool = True,
                 showReturnButton: bool = False, collapsible: bool = True) -> None:
        """
        Parameters
        ----------
        parent: widget
            parent widget

        showMenuButton: bool
            whether to show menu button

        showReturnButton: bool
            whether to show return button

        collapsible: bool
            Is the navigation interface collapsible
        """
        super().__init__(parent=parent)
        self.panel = NavigationPanel(self, showReturnButton=showReturnButton)
        self.panel.setMenuButtonVisible(showMenuButton and collapsible)
        self.panel.setCollapsible(collapsible)
        self.panel.installEventFilter(self)
        self.panel.displayModeChanged.connect(self.displayModeChanged)

        self.resize(48, self.height())
        self.setMinimumWidth(48)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def addItem(self, routeKey: str, icon: Union[str, QIcon, FluentIconBase], text: str,
                onClick: Optional[Callable[[], None]] = None,
                selectable: bool = True, position: NavigationItemPosition = NavigationItemPosition.TOP,
                tooltip: Optional[str] = None,
                parentRouteKey: Optional[str] = None) -> NavigationTreeWidget:
        """ add navigation item

        Parameters
        ----------
        routKey: str
            the unique name of item

        icon: str | QIcon | FluentIconBase
            the icon of navigation item

        text: str
            the text of navigation item

        onClick: callable
            the slot connected to item clicked signal

        selectable: bool
            whether the item is selectable

        position: NavigationItemPosition
            where the button is added

        tooltip: str
            the tooltip of item

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidgetBase`
        """
        return self.insertItem(-1, routeKey, icon, text, onClick, selectable, position, tooltip, parentRouteKey)

    def addWidget(self, routeKey: str, widget: NavigationWidget, onClick: Optional[Callable[[], None]] = None,
                  position: NavigationItemPosition = NavigationItemPosition.TOP,
                  tooltip: Optional[str] = None, parentRouteKey: Optional[str] = None) -> None:
        """ add custom widget

        Parameters
        ----------
        routKey: str
            the unique name of item

        widget: NavigationWidget
            the custom widget to be added

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the widget is added

        tooltip: str
            the tooltip of widget

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidgetBase`
        """
        self.insertWidget(-1, routeKey, widget, onClick, position, tooltip, parentRouteKey)

    def insertItem(self, index: int, routeKey: str, icon: Union[str, QIcon, FluentIconBase], text: str,
                   onClick=None, selectable=True, position=NavigationItemPosition.TOP, tooltip: str = None,
                   parentRouteKey: str = None) -> NavigationTreeWidget:
        """ insert navigation item

        Parameters
        ----------
        index: int
            insert position

        routKey: str
            the unique name of item

        icon: str | QIcon | FluentIconBase
            the icon of navigation item

        text: str
            the text of navigation item

        onClick: callable
            the slot connected to item clicked signal

        selectable: bool
            whether the item is selectable

        position: NavigationItemPosition
            where the item is added

        tooltip: str
            the tooltip of item

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidgetBase`
        """
        w = self.panel.insertItem(index, routeKey, icon, text, onClick, selectable, position, tooltip, parentRouteKey)
        self.setMinimumHeight(self.panel.layoutMinHeight())
        return w

    def insertWidget(self, index: int, routeKey: str, widget: NavigationWidget, onClick=None,
                     position=NavigationItemPosition.TOP, tooltip: str = None, parentRouteKey: str = None):
        """ insert custom widget

        Parameters
        ----------
        index: int
            insert position

        routKey: str
            the unique name of item

        widget: NavigationWidget
            the custom widget to be added

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the widget is added

        tooltip: str
            the tooltip of widget

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidgetBase`
        """
        self.panel.insertWidget(index, routeKey, widget, onClick, position, tooltip, parentRouteKey)
        self.setMinimumHeight(self.panel.layoutMinHeight())

    def addSeparator(self, position=NavigationItemPosition.TOP):
        """ add separator

        Parameters
        ----------
        position: NavigationPostion
            where to add the separator
        """
        self.insertSeparator(-1, position)

    def addItemHeader(self, text: str, position=NavigationItemPosition.TOP):
        """ add item header for grouping navigation items

        Parameters
        ----------
        text: str
            header text to display

        position: NavigationItemPosition
            where the header is added

        Returns
        -------
        NavigationItemHeader
            created header widget
        """
        return self.panel.addItemHeader(text, position)

    def insertItemHeader(self, index: int, text: str, position=NavigationItemPosition.TOP):
        """ insert item header for grouping navigation items

        Parameters
        ----------
        index: int
            insert position

        text: str
            header text to display

        position: NavigationItemPosition
            where the header is added

        Returns
        -------
        NavigationItemHeader
            created header widget
        """
        return self.panel.insertItemHeader(index, text, position)

    def addUserCard(self, routeKey: str, avatar: Union[str, QIcon, FluentIconBase] = None,
                    title: str = '', subtitle: str = '', onClick=None,
                    position=NavigationItemPosition.TOP, aboveMenuButton: bool = False):
        """ add user card to navigation panel

        Parameters
        ----------
        routeKey: str
            the unique name of user card

        avatar: str | QIcon | FluentIconBase
            avatar image or icon

        title: str
            user name or title text

        subtitle: str
            subtitle text (e.g., email, status)

        onClick: callable
            the slot connected to card clicked signal

        position: NavigationItemPosition
            where the card is added

        aboveMenuButton: bool
            whether to place the card above the menu button (expand/collapse button)

        Returns
        -------
        NavigationUserCard
            created user card widget
        """
        card = NavigationUserCard(self)

        if avatar:
            if isinstance(avatar, FluentIconBase):
                card.setAvatarIcon(avatar)
            else:
                card.setAvatar(avatar)

        card.setTitle(title)
        card.setSubtitle(subtitle)

        # calculate insert index if placing above menu button
        index = -1
        if aboveMenuButton and position == NavigationItemPosition.TOP:
            # find menu button index in top layout
            layout = self.panel.topLayout
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item and item.widget() == self.panel.menuButton:
                    index = i
                    break

        if index >= 0:
            self.panel.insertWidget(index, routeKey, card, onClick, position)
        else:
            self.addWidget(routeKey, card, onClick, position)

        return card

    def insertSeparator(self, index: int, position=NavigationItemPosition.TOP):
        """ add separator

        Parameters
        ----------
        index: int
            insert position

        position: NavigationPostion
            where to add the separator
        """
        self.panel.insertSeparator(index, position)
        self.setMinimumHeight(self.panel.layoutMinHeight())

    def removeWidget(self, routeKey: str) -> None:
        """ remove widget

        Parameters
        ----------
        routKey: str
            the unique name of item
        """
        self.panel.removeWidget(routeKey)

    def setCurrentItem(self, name: str) -> None:
        """ set current selected item

        Parameters
        ----------
        name: str
            the unique name of item
        """
        self.panel.setCurrentItem(name)

    def expand(self, useAni=True):
        """ expand navigation panel """
        self.panel.expand(useAni)

    def toggle(self):
        """ toggle navigation panel """
        self.panel.toggle()

    def setExpandWidth(self, width: int):
        """ set the maximum width """
        self.panel.setExpandWidth(width)

    def setAutoExpandWidthEnabled(self, enabled: bool = True):
        """ set whether expand width is computed automatically from navigation items """
        self.panel.setAutoExpandWidthEnabled(enabled)

    def isAutoExpandWidthEnabled(self) -> bool:
        """ whether auto expand width is enabled """
        return self.panel.isAutoExpandWidthEnabled()

    def effectiveExpandWidth(self) -> int:
        """ return the currently effective expand width """
        return self.panel.effectiveExpandWidth()

    def setMinimumExpandWidth(self, width: int):
        """ Set the minimum window width that allows panel to be expanded """
        self.panel.setMinimumExpandWidth(width)

    def setMenuButtonVisible(self, isVisible: bool):
        """ set whether the menu button is visible """
        self.panel.setMenuButtonVisible(isVisible)

    def setReturnButtonVisible(self, isVisible: bool):
        """ set whether the return button is visible """
        self.panel.setReturnButtonVisible(isVisible)

    def setCollapsible(self, collapsible: bool):
        self.panel.setCollapsible(collapsible)

    def isAcrylicEnabled(self):
        return self.panel.isAcrylicEnabled()

    def setAcrylicEnabled(self, isEnabled: bool):
        """ set whether the acrylic background effect is enabled """
        self.panel.setAcrylicEnabled(isEnabled)

    def isIndicatorAnimationEnabled(self):
        return self.panel.isIndicatorAnimationEnabled()

    def setIndicatorAnimationEnabled(self, isEnabled: bool):
        """ set whether the indicator sliding animation is enabled """
        self.panel.setIndicatorAnimationEnabled(isEnabled)

    def isUpdateIndicatorPosOnCollapseFinished(self):
        return self.panel.isUpdateIndicatorPosOnCollapseFinished()

    def setUpdateIndicatorPosOnCollapseFinished(self, update: bool):
        """ set whether to update indicator position when collapese finished """
        self.panel.setUpdateIndicatorPosOnCollapseFinished(update)

    def setAutoResizeEnabled(self, enabled: bool):
        """ set whether the auto resize is enabled """
        self.panel.setAutoResizeEnabled(enabled)

    def setAutoResizeRange(self, collapse_width: int, expand_width: int):
        """ set the auto resize range
        
        Parameters
        ----------
        collapse_width: int
            window width threshold to collapse navigation panel
        
        expand_width: int
            window width threshold to expand navigation panel
        """
        self.panel.setAutoResizeRange(collapse_width, expand_width)

    def isAutoResizeEnabled(self) -> bool:
        """ whether the auto resize is enabled """
        return self.panel.isAutoResizeEnabled()

    def setAutoDetectContentMinimumWidthEnabled(self, enabled: bool = True):
        """ set whether horizontal non-navigation content minimum width is auto-detected """
        self.panel.setAutoDetectContentMinimumWidthEnabled(enabled)

    def isAutoDetectContentMinimumWidthEnabled(self) -> bool:
        """ whether content minimum width auto-detection is enabled """
        return self.panel.isAutoDetectContentMinimumWidthEnabled()

    def getAutoResizeRange(self) -> tuple:
        """ get the auto resize range (collapse_width, expand_width) """
        return self.panel.getAutoResizeRange()

    def widget(self, routeKey: str):
        return self.panel.widget(routeKey)

    def eventFilter(self, obj, e: QEvent):
        if obj is not self.panel or e.type() != QEvent.Resize:
            return super().eventFilter(obj, e)

        if self.panel.displayMode != NavigationDisplayMode.MENU:
            event = QResizeEvent(e)
            if event.oldSize().width() != event.size().width():
                self.setFixedWidth(event.size().width())

        return super().eventFilter(obj, e)

    def resizeEvent(self, e: QResizeEvent):
        if e.oldSize().height() != self.height():
            self.panel.setFixedHeight(self.height())
