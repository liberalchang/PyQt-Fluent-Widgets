# coding:utf-8
from enum import Enum
import math
from typing import Optional, Union

from PySide6.QtCore import Qt, QPropertyAnimation, QRect, QRectF, QSize, QEvent, QEasingCurve, Signal, QPoint
from PySide6.QtGui import QResizeEvent, QIcon, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFrame, QApplication, QHBoxLayout

from .navigation_widget import (NavigationTreeWidgetBase, NavigationToolButton, NavigationWidget, NavigationSeparator,
                                NavigationTreeWidget, NavigationTreeItem, NavigationPushButton,
                                NavigationAvatarWidget, NavigationUserCard,
                                NavigationFlyoutMenu, NavigationItemHeader, NavigationIndicator)
from ..widgets.acrylic_label import AcrylicBrush
from ..widgets.scroll_area import ScrollArea
from ..widgets.tool_tip import ToolTipFilter
from ..widgets.scroll_bar import ScrollBarHandleDisplayMode
from ..widgets.flyout import Flyout, FlyoutAnimationType, FlyoutViewBase, SlideRightFlyoutAnimationManager
from ..material.acrylic_flyout import AcrylicFlyout, AcrylicFlyoutViewBase
from ...common.material_surface import (
    SurfaceRole,
    SurfaceState,
    effective_material,
    effects_allowed,
    has_user_custom_qss,
    is_high_contrast,
    subscribe_material_surface,
    surface_spec,
)
from ...common.font import getFont
from ...common.router import qrouter
from ...common.style_sheet import FluentStyleSheet, isDarkTheme
from ...common.icon import FluentIconBase
from ...common.icon import FluentIcon as FIF


class NavigationDisplayMode(Enum):
    """ Navigation display mode """
    MINIMAL = 0
    COMPACT = 1
    EXPAND = 2
    MENU = 3


class NavigationItemPosition(Enum):
    """ Navigation item position """
    TOP = 0
    SCROLL = 1
    BOTTOM = 2


class NavigationToolTipFilter(ToolTipFilter):
    """ Navigation tool tip filter """

    def _canShowToolTip(self) -> bool:
        isVisible = super()._canShowToolTip()
        parent = self.parent()  # type: NavigationWidget
        return isVisible and parent.isCompacted


class RouteKeyError(Exception):
    """ Route key error """


class NavigationItem:
    """ Navigation item """

    def __init__(self, routeKey: str, parentRouteKey: str, widget: NavigationWidget):
        self.routeKey = routeKey
        self.parentRouteKey = parentRouteKey
        self.widget = widget


class NavigationPanel(QFrame):
    """ Navigation panel """

    displayModeChanged = Signal(NavigationDisplayMode)

    DEFAULT_EXPAND_WIDTH = 322
    MIN_AUTO_EXPAND_WIDTH = 120
    MAX_AUTO_EXPAND_WIDTH = 420
    DEFAULT_MINIMUM_EXPAND_WIDTH = 1008
    AUTO_RESIZE_DEFAULT_HYSTERESIS = 200
    MIN_AUTO_RESIZE_COLLAPSE_WIDTH = 200

    def __init__(self, parent: Optional[QWidget] = None, isMinimalEnabled: bool = False,
                 showReturnButton: bool = False) -> None:
        super().__init__(parent=parent)
        self._parent = parent   # type: QWidget
        self._isMenuButtonVisible = True
        self._isCollapsible = True
        self._isAcrylicEnabled = False
        
        # 自动伸缩相关属性
        self._isAutoResizeEnabled = False
        self._hasCustomAutoResizeRange = False
        self._autoResizeCollapseWidth = self.DEFAULT_MINIMUM_EXPAND_WIDTH - self.AUTO_RESIZE_DEFAULT_HYSTERESIS
        self._autoResizeExpandWidth = self.DEFAULT_MINIMUM_EXPAND_WIDTH
        self._lastAutoResizeWidth: Optional[int] = None

        # 自动计算展开宽度相关属性
        self._isAutoExpandWidthEnabled = False

        self._isIndicatorAnimationEnabled = True
        self._isUpdateIndicatorPosOnCollapseFinished = False

        self.indicator = NavigationIndicator(self)

        self.acrylicBrush = AcrylicBrush(self, 30)

        self.scrollArea = ScrollArea(self)
        self.scrollWidget = QWidget()

        self.menuButton = NavigationToolButton(FIF.MENU, self)

        self.vBoxLayout = NavigationItemLayout(self)
        self.topLayout = NavigationItemLayout()
        self.bottomLayout = NavigationItemLayout()
        self.scrollLayout = NavigationItemLayout(self.scrollWidget)

        self.items = {}   # type: Dict[str, NavigationItem]
        self.history = qrouter
        self._currentRouteKey = None

        self.expandAni = QPropertyAnimation(self, b'geometry', self)
        self.expandWidth = self.DEFAULT_EXPAND_WIDTH
        self.minimumExpandWidth = self.DEFAULT_MINIMUM_EXPAND_WIDTH

        self.isMinimalEnabled = isMinimalEnabled
        if isMinimalEnabled:
            self.displayMode = NavigationDisplayMode.MINIMAL
        else:
            self.displayMode = NavigationDisplayMode.COMPACT

        self.__initLayout()  # 先初始化布局
        self.__initWidget()  # 再初始化widget

    def __initWidget(self):
        self.resize(48, self.height())
        self.setAttribute(Qt.WA_StyledBackground)
        self.window().installEventFilter(self)

        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scrollArea.horizontalScrollBar().setEnabled(False)
        self.scrollArea.setWidget(self.scrollWidget)
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.enableTransparentBackground()
        self.scrollArea.scrollDelagate.vScrollBar.setHandleDisplayMode(ScrollBarHandleDisplayMode.ON_HOVER)

        self.expandAni.setEasingCurve(QEasingCurve.OutQuad)
        self.expandAni.setDuration(150)
        self.expandAni.valueChanged.connect(self._onExpandValueChanged)

        self.menuButton.clicked.connect(self.toggle)
        self.expandAni.finished.connect(self._onExpandAniFinished)
        self.indicator.aniFinished.connect(self._onIndicatorAniFinished)

        # add tool tip
        self.menuButton.installEventFilter(ToolTipFilter(self.menuButton, 1000))
        self.menuButton.setToolTip(self.tr('Open Navigation'))

        self.scrollWidget.setObjectName('scrollWidget')
        self.setProperty('menu', False)
        FluentStyleSheet.NAVIGATION_INTERFACE.apply(self)
        FluentStyleSheet.NAVIGATION_INTERFACE.apply(self.scrollWidget)
        subscribe_material_surface(self, self._onMaterialSurfaceChanged)
        # 移除重复的__initLayout()调用，已经在__init__中调用过了

    def _onMaterialSurfaceChanged(self):
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth()
        self.update()

    def __initLayout(self):
        self.vBoxLayout.setContentsMargins(0, 32, 0, 5)  # 顶部边距32px (完全避免重叠)
        self.topLayout.setContentsMargins(4, 4, 4, 4)  # 增加topLayout的内边距
        self.bottomLayout.setContentsMargins(4, 0, 4, 0)
        self.scrollLayout.setContentsMargins(4, 0, 4, 0)
        self.vBoxLayout.setSpacing(4)
        self.topLayout.setSpacing(4)
        self.bottomLayout.setSpacing(4)
        self.scrollLayout.setSpacing(4)

        self.vBoxLayout.addLayout(self.topLayout, 0)
        self.vBoxLayout.addWidget(self.scrollArea, 1)
        self.vBoxLayout.addLayout(self.bottomLayout, 0)

        self.vBoxLayout.setAlignment(Qt.AlignTop)
        self.topLayout.setAlignment(Qt.AlignTop)
        self.scrollLayout.setAlignment(Qt.AlignTop)
        self.bottomLayout.setAlignment(Qt.AlignBottom)

        self.topLayout.addWidget(self.menuButton, 0, Qt.AlignTop)

    def _updateAcrylicColor(self):
        spec = surface_spec(self, SurfaceRole.POPUP, SurfaceState.NORMAL)
        tintColor = QColor(spec.background)
        tintColor.setAlpha(200 if spec.dark else 180)
        luminosityColor = QColor(0, 0, 0, 0) if spec.dark else QColor(255, 255, 255, 0)

        self.acrylicBrush.tintColor = tintColor
        self.acrylicBrush.luminosityColor = luminosityColor

    def isIndicatorAnimationEnabled(self):
        return self._isIndicatorAnimationEnabled

    def setIndicatorAnimationEnabled(self, isEnabled: bool):
        self._isIndicatorAnimationEnabled = isEnabled

    def isUpdateIndicatorPosOnCollapseFinished(self):
        return self._isUpdateIndicatorPosOnCollapseFinished

    def setUpdateIndicatorPosOnCollapseFinished(self, update: bool):
        self._isUpdateIndicatorPosOnCollapseFinished = update

    def _expandModeThreshold(self) -> int:
        """ Minimum window width where expand() enters side-by-side EXPAND mode. """
        return self.minimumExpandWidth + self.effectiveExpandWidth() - self.DEFAULT_EXPAND_WIDTH

    def setAutoExpandWidthEnabled(self, enabled: bool = True):
        """ Enable or disable automatic expand width calculation from navigation items. """
        self._isAutoExpandWidthEnabled = bool(enabled)
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth()
            if self._isAutoResizeEnabled and self.window() is not None:
                self._lastAutoResizeWidth = None
                self._checkAutoResize(self.window().width())

    def isAutoExpandWidthEnabled(self) -> bool:
        """ Return whether automatic expand width calculation is enabled. """
        return self._isAutoExpandWidthEnabled

    def effectiveExpandWidth(self) -> int:
        """ Return the currently effective expand width. """
        if self._isAutoExpandWidthEnabled:
            return self._calculateAutoExpandWidth()
        return int(self.expandWidth)

    def _calculateAutoExpandWidth(self, exclude=None) -> int:
        """ Measure registered navigation items and compute a suitable panel expand width. """
        excluded = set(exclude) if exclude else set()
        max_item_width = 0.0
        # 10 = panel-to-item width delta (4+4 layout margins + 2px breathing),
        # 8 = safety margin for text rendering and hover scrollbar overlap.
        panel_padding = 18.0

        seen = set()
        for w in self.findChildren(NavigationWidget):
            if w in excluded or id(w) in seen:
                continue
            seen.add(id(w))

            if isinstance(w, (NavigationToolButton, NavigationSeparator)):
                continue

            if isinstance(w, NavigationTreeWidget):
                item = w.itemWidget
                if item in excluded:
                    continue
                text = item.text()
                if not text:
                    continue
                m = item._margins()
                left = (44.0 + m.left()) if not item.icon().isNull() else (16.0 + m.left())
                right_pad = 13.0 + m.right()
                tw = QFontMetrics(item.font()).horizontalAdvance(text)
                max_item_width = max(max_item_width, left + tw + right_pad)
                continue

            if isinstance(w, NavigationTreeItem) and isinstance(w.parentWidget(), NavigationTreeWidget):
                continue

            if isinstance(w, NavigationItemHeader):
                text = w.text()
                if not text:
                    continue
                tw = QFontMetrics(w.font()).horizontalAdvance(text)
                max_item_width = max(max_item_width, 16.0 + tw + 16.0)
                continue

            if isinstance(w, NavigationUserCard):
                title = w.title()
                subtitle = w.subtitle()
                if not title and not subtitle:
                    continue
                title_w = QFontMetrics(getFont(w._titleSize, QFont.Bold)).horizontalAdvance(title) if title else 0
                sub_w = QFontMetrics(getFont(w._subtitleSize)).horizontalAdvance(subtitle) if subtitle else 0
                # Expanded avatar radius=32 (diameter 64) + left margin 16 + gap 12 = 92, right pad 16.
                max_item_width = max(max_item_width, 92.0 + max(title_w, sub_w) + 16.0)
                continue

            if isinstance(w, NavigationAvatarWidget):
                name = w.name
                if not name:
                    continue
                tw = QFontMetrics(w.font()).horizontalAdvance(name)
                max_item_width = max(max_item_width, 44.0 + tw + 13.0)
                continue

            if isinstance(w, NavigationPushButton):
                text = w.text()
                if not text:
                    continue
                m = w._margins()
                left = (44.0 + m.left()) if not w.icon().isNull() else (16.0 + m.left())
                right_pad = 13.0 + m.right()
                tw = QFontMetrics(w.font()).horizontalAdvance(text)
                max_item_width = max(max_item_width, left + tw + right_pad)

        if max_item_width <= 0:
            return self.DEFAULT_EXPAND_WIDTH

        width = int(math.ceil(max_item_width + panel_padding))
        return max(self.MIN_AUTO_EXPAND_WIDTH, min(self.MAX_AUTO_EXPAND_WIDTH, width))

    def _applyItemExpandWidth(self, panel_width: int, widget: Optional[NavigationWidget] = None):
        """ Apply per-instance expand width to one or all items belonging to this panel. """
        item_width = max(40, int(panel_width) - 10)
        if widget is not None:
            widget.setExpandWidth(item_width)
            return
        for w in self.findChildren(NavigationWidget):
            w.setExpandWidth(item_width)

    def _updateAutoExpandWidth(self, exclude=None, resizeIfExpanded: bool = True) -> int:
        if not self._isAutoExpandWidthEnabled:
            return int(self.expandWidth)

        new_width = self._calculateAutoExpandWidth(exclude=exclude)
        self.expandWidth = new_width
        self._applyItemExpandWidth(new_width)

        if (
            resizeIfExpanded
            and self.displayMode in (NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU)
            and self.expandAni.state() != QPropertyAnimation.Running
            and self.width() != new_width
        ):
            self.resize(new_width, self.height())
            if (
                self.displayMode == NavigationDisplayMode.EXPAND
                and self._parent is not None
                and not self._parent.isWindow()
                and self.parent() is self._parent
            ):
                self._parent.setFixedWidth(new_width)

        return new_width

    def setAutoResizeEnabled(self, enabled: bool):
        """ 设置是否启用自动伸缩功能 """
        self._isAutoResizeEnabled = bool(enabled)
        self._lastAutoResizeWidth = None
        if self._isAutoResizeEnabled and self.window() is not None:
            w = self.window().width()
            if w > 0:
                self._lastAutoResizeWidth = w
                self._checkAutoResize(w)

    def setAutoResizeRange(self, collapse_width: int, expand_width: int):
        """ 设置自动伸缩范围
        
        Parameters
        ----------
        collapse_width: int
            折叠导航栏的窗口宽度阈值
        
        expand_width: int
            展开导航栏的窗口宽度阈值
        """
        if collapse_width >= expand_width:
            raise ValueError("折叠宽度必须小于展开宽度")
        
        self._hasCustomAutoResizeRange = True
        self._autoResizeCollapseWidth = int(collapse_width)
        self._autoResizeExpandWidth = int(expand_width)
        self._lastAutoResizeWidth = None

    def isAutoResizeEnabled(self) -> bool:
        """ 是否启用自动伸缩 """
        return self._isAutoResizeEnabled

    def getAutoResizeRange(self) -> tuple:
        """ 获取当前有效的自动伸缩范围 (collapse_width, expand_width) """
        expand_mode_threshold = self._expandModeThreshold()
        if self._hasCustomAutoResizeRange:
            eff_expand = max(self._autoResizeExpandWidth, expand_mode_threshold)
            eff_collapse = min(self._autoResizeCollapseWidth, eff_expand - 1)
            return (max(0, eff_collapse), eff_expand)

        eff_expand = expand_mode_threshold
        eff_collapse = max(
            self.MIN_AUTO_RESIZE_COLLAPSE_WIDTH,
            eff_expand - self.AUTO_RESIZE_DEFAULT_HYSTERESIS,
        )
        if eff_collapse >= eff_expand:
            eff_collapse = max(0, eff_expand - 1)
        return (eff_collapse, eff_expand)

    def _checkAutoResize(self, window_width: int):
        """ 检查是否需要自动伸缩 """
        if not self._isAutoResizeEnabled:
            return

        collapse_width, expand_width = self.getAutoResizeRange()

        # 宽进严出策略：
        # - 折叠：窗口宽度 < 折叠阈值时自动折叠（若正在展开动画中，立即反向折叠）
        # - 展开：窗口宽度 >= 展开阈值时进入并排 EXPAND（含从 MENU 覆盖层或折叠动画中切换回 EXPAND）
        # - 中间态：保持当前状态
        is_running = self.expandAni.state() == QPropertyAnimation.Running
        is_expanding = is_running and bool(self.expandAni.property('expand'))
        is_collapsing = is_running and not bool(self.expandAni.property('expand'))

        if window_width < collapse_width:
            if self.displayMode in (NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU) or is_expanding:
                self.collapse()
        elif window_width >= expand_width:
            if (
                self.displayMode in (
                    NavigationDisplayMode.COMPACT,
                    NavigationDisplayMode.MINIMAL,
                    NavigationDisplayMode.MENU,
                )
                or is_collapsing
            ):
                self.expand()

    def widget(self, routeKey: str):
        if routeKey not in self.items:
            raise RouteKeyError(f"`{routeKey}` is illegal.")

        return self.items[routeKey].widget

    def addItem(self, routeKey: str, icon: Union[str, QIcon, FluentIconBase], text: str, onClick=None, selectable=True,
                position=NavigationItemPosition.TOP, tooltip: str = None, parentRouteKey: str = None):
        """ add navigation item

        Parameters
        ----------
        routeKey: str
            the unique name of item

        icon: str | QIcon | FluentIconBase
            the icon of navigation item

        text: str
            the text of navigation item

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the button is added

        selectable: bool
            whether the item is selectable

        tooltip: str
            the tooltip of item

        parentRouteKey: str
            the route key of parent item, the parent widget should be `NavigationTreeWidget`
        """
        return self.insertItem(-1, routeKey, icon, text, onClick, selectable, position, tooltip, parentRouteKey)

    def addWidget(self, routeKey: str, widget: NavigationWidget, onClick=None, position=NavigationItemPosition.TOP,
                  tooltip: str = None, parentRouteKey: str = None):
        """ add custom widget

        Parameters
        ----------
        routeKey: str
            the unique name of item

        widget: NavigationWidget
            the custom widget to be added

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the button is added

        tooltip: str
            the tooltip of widget

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidget`
        """
        self.insertWidget(-1, routeKey, widget, onClick, position, tooltip, parentRouteKey)

    def insertItem(self, index: int, routeKey: str, icon: Union[str, QIcon, FluentIconBase], text: str, onClick=None,
                   selectable=True, position=NavigationItemPosition.TOP, tooltip: str = None, parentRouteKey=None):
        """ insert navigation tree item

        Parameters
        ----------
        index: int
            the insert position of parent widget

        routeKey: str
            the unique name of item

        icon: str | QIcon | FluentIconBase
            the icon of navigation item

        text: str
            the text of navigation item

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the button is added

        selectable: bool
            whether the item is selectable

        tooltip: str
            the tooltip of item

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidget`
        """
        if routeKey in self.items:
            return

        w = NavigationTreeWidget(icon, text, selectable, self)
        self.insertWidget(index, routeKey, w, onClick, position, tooltip, parentRouteKey)
        return w

    def insertWidget(self, index: int, routeKey: str, widget: NavigationWidget, onClick=None,
                     position=NavigationItemPosition.TOP, tooltip: str = None, parentRouteKey: str = None):
        """ insert custom widget

        Parameters
        ----------
        index: int
            insert position

        routeKey: str
            the unique name of item

        widget: NavigationWidget
            the custom widget to be added

        onClick: callable
            the slot connected to item clicked signal

        position: NavigationItemPosition
            where the button is added

        tooltip: str
            the tooltip of widget

        parentRouteKey: str
            the route key of parent item, the parent item should be `NavigationTreeWidget`
        """
        if routeKey in self.items:
            return

        self._registerWidget(routeKey, parentRouteKey, widget, onClick, tooltip)
        if parentRouteKey:
            self.widget(parentRouteKey).insertChild(index, widget)
        else:
            self._insertWidgetToLayout(index, widget, position)
        self._applyItemExpandWidth(self.expandWidth, widget)
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth()

    def addSeparator(self, position=NavigationItemPosition.TOP):
        """ add separator

        Parameters
        ----------
        position: NavigationPostion
            where to add the separator
        """
        self.insertSeparator(-1, position)

    def insertSeparator(self, index: int, position=NavigationItemPosition.TOP):
        """ add separator

        Parameters
        ----------
        index: int
            insert position

        position: NavigationPostion
            where to add the separator
        """
        separator = NavigationSeparator(self)
        self._insertWidgetToLayout(index, separator, position)
        self._applyItemExpandWidth(self.expandWidth, separator)
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth()

    def addItemHeader(self, text: str, position=NavigationItemPosition.TOP):
        """ add item header

        Parameters
        ----------
        text: str
            header text

        position: NavigationItemPosition
            where to add the header

        Returns
        -------
        NavigationItemHeader
            created header widget
        """
        return self.insertItemHeader(-1, text, position)

    def insertItemHeader(self, index: int, text: str, position=NavigationItemPosition.TOP):
        """ insert item header

        Parameters
        ----------
        index: int
            insert position

        text: str
            header text

        position: NavigationItemPosition
            where to add the header

        Returns
        -------
        NavigationItemHeader
            created header widget
        """
        header = NavigationItemHeader(text, self)
        self._insertWidgetToLayout(index, header, position)

        # set compacted state based on current display mode
        isCompacted = self.displayMode not in [NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU]
        self._applyItemExpandWidth(self.expandWidth, header)
        header.setCompacted(isCompacted)
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth()

        return header

    def _registerWidget(self, routeKey: str, parentRouteKey: str, widget: NavigationWidget, onClick, tooltip: str):
        """ register widget """
        widget.clicked.connect(self._onWidgetClicked)

        if onClick is not None:
            widget.clicked.connect(onClick)

        widget.setProperty('routeKey', routeKey)
        widget.setProperty('parentRouteKey', parentRouteKey)
        self.items[routeKey] = NavigationItem(routeKey, parentRouteKey, widget)

        if self.displayMode in [NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU]:
            widget.setCompacted(False)

        if tooltip:
            widget.setToolTip(tooltip)
            widget.installEventFilter(NavigationToolTipFilter(widget, 1000))

    def _insertWidgetToLayout(self, index: int, widget: NavigationWidget, position: NavigationItemPosition):
        """ insert widget to layout """
        if position == NavigationItemPosition.TOP:
            widget.setParent(self)
            self.topLayout.insertWidget(index, widget, 0, Qt.AlignTop)
        elif position == NavigationItemPosition.SCROLL:
            widget.setParent(self.scrollWidget)
            self.scrollLayout.insertWidget(index, widget, 0, Qt.AlignTop)
        else:
            widget.setParent(self)
            self.bottomLayout.insertWidget(index, widget, 0, Qt.AlignBottom)

        widget.show()

    def removeWidget(self, routeKey: str):
        """ remove widget

        Parameters
        ----------
        routeKey: str
            the unique name of item
        """
        if routeKey not in self.items:
            return

        if self._currentRouteKey == routeKey:
            self._currentRouteKey = None

        item = self.items.pop(routeKey)

        if item.parentRouteKey is not None:
            self.widget(item.parentRouteKey).removeChild(item.widget)

        removed = {item.widget}
        if isinstance(item.widget, NavigationTreeWidgetBase):
            for child in item.widget.findChildren(NavigationWidget, options=Qt.FindChildrenRecursively):
                removed.add(child)
                key = child.property('routeKey')
                if key is None:
                    continue

                self.items.pop(key)
                child.deleteLater()
                self.history.remove(key)

        item.widget.deleteLater()
        self.history.remove(routeKey)
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth(exclude=removed)

    def setMenuButtonVisible(self, isVisible: bool):
        """ set whether the menu button is visible """
        self._isMenuButtonVisible = isVisible
        self.menuButton.setVisible(isVisible)

    def setReturnButtonVisible(self, isVisible: bool):
        return

    def setCollapsible(self, on: bool):
        self._isCollapsible = on
        if not on and self.displayMode != NavigationDisplayMode.EXPAND:
            self.expand(False)

    def setExpandWidth(self, width: int):
        """ set the maximum width (switches to manual width mode) """
        if width <= 42:
            return

        self._isAutoExpandWidthEnabled = False
        self.expandWidth = int(width)
        self._applyItemExpandWidth(self.expandWidth)
        if (
            self.displayMode in (NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU)
            and self.expandAni.state() != QPropertyAnimation.Running
            and self.width() != self.expandWidth
        ):
            self.resize(self.expandWidth, self.height())
            if (
                self.displayMode == NavigationDisplayMode.EXPAND
                and self._parent is not None
                and not self._parent.isWindow()
                and self.parent() is self._parent
            ):
                self._parent.setFixedWidth(self.expandWidth)

    def setMinimumExpandWidth(self, width: int):
        """ Set the minimum window width that allows panel to be expanded """
        self.minimumExpandWidth = width

    def setAcrylicEnabled(self, isEnabled: bool):
        if isEnabled == self.isAcrylicEnabled():
            return

        self._isAcrylicEnabled = isEnabled
        self.setProperty("transparent", self._canDrawAcrylic())
        self.setStyle(QApplication.style())
        self.update()

    def isAcrylicEnabled(self):
        """ whether the acrylic effect is enabled """
        return self._isAcrylicEnabled

    def expand(self, useAni=True):
        """ expand navigation panel """
        if self._isAutoExpandWidthEnabled:
            self._updateAutoExpandWidth(resizeIfExpanded=False)

        target_width = int(self.expandWidth)
        prev_mode = self.displayMode
        is_running = self.expandAni.state() == QPropertyAnimation.Running

        # determine the display mode according to the width of window
        # https://learn.microsoft.com/en-us/windows/apps/design/controls/navigationview#default
        expandThreshold = self._expandModeThreshold()
        if (self.window().width() >= expandThreshold and not self.isMinimalEnabled) or not self._isCollapsible:
            new_mode = NavigationDisplayMode.EXPAND
        else:
            new_mode = NavigationDisplayMode.MENU

        if is_running:
            was_expanding = bool(self.expandAni.property('expand'))
            if (
                useAni
                and was_expanding
                and prev_mode == new_mode
                and self.expandAni.endValue().width() == target_width
            ):
                return
            self.expandAni.stop()

        self._stopIndicatorAnimation()
        self._applyItemExpandWidth(target_width)
        self._setWidgetCompacted(False)
        self._restoreTreeExpandState(useAni)
        self.expandAni.setProperty('expand', True)
        self.menuButton.setToolTip(self.tr('Close Navigation'))

        self.displayMode = new_mode
        if new_mode == NavigationDisplayMode.EXPAND:
            if self.property('menu'):
                self.setProperty('menu', False)
                self.setStyle(QApplication.style())
            if self._parent is not None and not self._parent.isWindow() and self.parent() is not self._parent:
                self.setParent(self._parent)
                self.move(0, 0)
                if self._parent.height() > 0:
                    self.setFixedHeight(self._parent.height())
                self.show()
            if prev_mode == NavigationDisplayMode.MENU and self._parent is not None and not self._parent.isWindow():
                self._parent.setFixedWidth(target_width)
        else:
            self.setProperty('menu', True)
            self.setStyle(QApplication.style())

            # grab acrylic image
            if self._canDrawAcrylic():
                self.acrylicBrush.grabImage(
                    QRect(self.mapToGlobal(QPoint()), QSize(target_width, self.height())))

            if self._parent is not None and not self._parent.isWindow() and self.parent() is not self.window():
                pos = self._parent.pos()
                self.setParent(self.window())
                self.move(pos)

            self.show()

        if useAni:
            start_width = self.width()
            self.displayModeChanged.emit(self.displayMode)
            if start_width == target_width and prev_mode == NavigationDisplayMode.MENU and new_mode == NavigationDisplayMode.EXPAND:
                self._onExpandAniFinished()
                return
            self.expandAni.setStartValue(
                QRect(self.pos(), QSize(start_width, self.height())))
            self.expandAni.setEndValue(
                QRect(self.pos(), QSize(target_width, self.height())))
            self.expandAni.start()
        else:
            self.resize(target_width, self.height())
            self._onExpandAniFinished()
            if prev_mode != self.displayMode:
                self.displayModeChanged.emit(self.displayMode)

    def collapse(self):
        """ collapse navigation panel """
        # stop animation if current selected item is not root node
        if self.currentItem() and self.currentItem().property('parentRouteKey'):
            self._stopIndicatorAnimation()

        is_running = self.expandAni.state() == QPropertyAnimation.Running
        if is_running:
            if not bool(self.expandAni.property('expand')):
                return
            self.expandAni.stop()
        elif self.displayMode in (NavigationDisplayMode.COMPACT, NavigationDisplayMode.MINIMAL) and self.width() <= 48:
            return

        for item in self.items.values():
            w = item.widget
            if isinstance(w, NavigationTreeWidgetBase) and w.isRoot():
                w.saveExpandState()
                w.setExpanded(False)

        self.expandAni.setStartValue(
            QRect(self.pos(), QSize(self.width(), self.height())))
        self.expandAni.setEndValue(
            QRect(self.pos(), QSize(48, self.height())))
        self.expandAni.setProperty('expand', False)
        self.expandAni.start()

        self.menuButton.setToolTip(self.tr('Open Navigation'))

    def _stopIndicatorAnimation(self):
        self.indicator.stopAnimation()
        self._onIndicatorAniFinished()

    def _restoreTreeExpandState(self, useAni=True):
        for item in self.items.values():
            w = item.widget
            if isinstance(w, NavigationTreeWidgetBase) and w.isRoot():
                w.restoreExpandState(useAni)

    def toggle(self):
        """ toggle navigation panel """
        if self.displayMode in [NavigationDisplayMode.COMPACT, NavigationDisplayMode.MINIMAL]:
            self.expand()
        else:
            self.collapse()

    def setCurrentItem(self, routeKey: str):
        """ set current selected item

        Parameters
        ----------
        routeKey: str
            the unique name of item
        """
        if routeKey not in self.items or routeKey == self._currentRouteKey:
            return

        prevItem = self.currentItem()
        self._currentRouteKey = routeKey

        # find the items to display indicator animation
        newItem = self.currentItem()
        newIndicatorItem = self._findIndicatorItem(newItem)
        prevIndicatorItem = self._findIndicatorItem(prevItem)

        # early return if indicator is not enabled or previous selected item is None
        if not (self.isIndicatorAnimationEnabled() and prevItem and prevIndicatorItem and newIndicatorItem):
            for k, item in self.items.items():
                item.widget.setSelected(k == routeKey)

            return

        # calculate the start and final geometry for animation
        preIndicatorRect = self._getIndicatorRect(prevIndicatorItem)
        newIndicatorRect = self._getIndicatorRect(newIndicatorItem)

        # start animation
        prevItem.setSelected(False)
        prevIndicatorItem.setSelected(False)
        newIndicatorItem.setAboutSelected(True)
        self.indicator.setIndicatorColor(newItem.lightIndicatorColor, newItem.darkIndicatorColor)
        self.indicator.startAnimation(preIndicatorRect, newIndicatorRect)

    def currentItem(self):
        return self.widget(self._currentRouteKey) if self._currentRouteKey else None

    def _findIndicatorItem(self, item: NavigationWidget):
        parent = item
        while parent:
            if isinstance(parent, NavigationWidget) and parent.isVisible():
                break

            parent = parent.parent()

        return parent

    def _getIndicatorRect(self, item: NavigationWidget):
        if not item:
            return QRect()

        pos = item.mapTo(self, QPoint(0, 0))
        rect = item.indicatorRect()
        return rect.translated(pos)

    def _onIndicatorAniFinished(self):
        item = self.currentItem()
        if not item:
            return

        item.setSelected(True)

        indicatorItem = self._findIndicatorItem(item)
        if indicatorItem:
            indicatorItem.setAboutSelected(False)

        self.indicator.hide()

    def _onWidgetClicked(self):
        widget = self.sender()  # type: NavigationWidget
        if not widget.isSelectable:
            return self._showFlyoutNavigationMenu(widget)

        self.setCurrentItem(widget.property('routeKey'))

        isLeaf = not isinstance(widget, NavigationTreeWidgetBase) or widget.isLeaf()
        if self.displayMode == NavigationDisplayMode.MENU and isLeaf:
            self.collapse()
        elif self.isCollapsed():
            self._showFlyoutNavigationMenu(widget)

    def _showFlyoutNavigationMenu(self, widget: NavigationTreeWidget):
        """ show flyout navigation menu """
        if not (self.isCollapsed() and isinstance(widget, NavigationTreeWidget)):
            return

        if not widget.isRoot() or widget.isLeaf():
            return

        layout = QHBoxLayout()

        if self._canDrawAcrylic():
            view = AcrylicFlyoutViewBase()
            view.setLayout(layout)
            flyout = AcrylicFlyout(view, self.window())
        else:
            view = FlyoutViewBase()
            view.setLayout(layout)
            flyout = Flyout(view, self.window())

        # add navigation menu to flyout
        menu = NavigationFlyoutMenu(widget, view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(menu)

        # execuse flyout animation
        flyout.resize(flyout.sizeHint())
        pos = SlideRightFlyoutAnimationManager(flyout).position(widget)
        flyout.exec(pos, FlyoutAnimationType.SLIDE_RIGHT)

        menu.expanded.connect(lambda: self._adjustFlyoutMenuSize(flyout, widget, menu))

    def _adjustFlyoutMenuSize(self, flyout: Flyout, widget: NavigationTreeWidget, menu: NavigationFlyoutMenu):
        flyout.view.setFixedSize(menu.size())
        flyout.setFixedSize(flyout.layout().sizeHint())

        manager = flyout.aniManager
        pos = manager.position(widget)

        rect = self.window().geometry()
        w, h = flyout.sizeHint().width() + 5, flyout.sizeHint().height()
        x = max(rect.left(), min(pos.x(), rect.right() - w))
        y = max(rect.top() + 42, min(pos.y() - 4, rect.bottom() - h + 5))
        flyout.move(x, y)

    def isCollapsed(self):
        return self.displayMode == NavigationDisplayMode.COMPACT

    def changeEvent(self, e: QEvent):
        if self._isAutoExpandWidthEnabled and e.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self._updateAutoExpandWidth()
        super().changeEvent(e)

    def eventFilter(self, obj, e: QEvent):
        if obj is not self.window():
            return super().eventFilter(obj, e)

        if e.type() == QEvent.MouseButtonRelease:
            if not self.geometry().contains(e.pos()) and self.displayMode == NavigationDisplayMode.MENU:
                self.collapse()
        elif e.type() == QEvent.Show:
            if self._isAutoResizeEnabled:
                w = self.window().width()
                if w != self._lastAutoResizeWidth:
                    self._lastAutoResizeWidth = w
                    self._checkAutoResize(w)
        elif e.type() == QEvent.Resize:
            w = QResizeEvent(e).size().width()
            
            # 优先检查自动伸缩（仅在宽度实际变化时触发）
            if self._isAutoResizeEnabled:
                if w != self._lastAutoResizeWidth:
                    self._lastAutoResizeWidth = w
                    self._checkAutoResize(w)
            elif self._isCollapsible:
                # 原有的逻辑（尊重 _isCollapsible）
                if w < self.minimumExpandWidth and self.displayMode == NavigationDisplayMode.EXPAND:
                    self.collapse()
                elif w >= self.minimumExpandWidth and self.displayMode == NavigationDisplayMode.COMPACT and \
                        not self._isMenuButtonVisible:
                    self.expand()

        return super().eventFilter(obj, e)

    def _onExpandAniFinished(self):
        if not self.expandAni.property('expand'):
            if self.isMinimalEnabled:
                self.displayMode = NavigationDisplayMode.MINIMAL
            else:
                self.displayMode = NavigationDisplayMode.COMPACT

            self.setProperty('menu', False)
            self.setStyle(QApplication.style())
            self._setWidgetCompacted(True)

            if self.isUpdateIndicatorPosOnCollapseFinished():
                self._stopIndicatorAnimation()

            if self._parent is not None and not self._parent.isWindow():
                if self.parent() is not self._parent:
                    self.setParent(self._parent)
                self.move(0, 0)
                if self._parent.height() > 0:
                    self.resize(48, self._parent.height())
                self._parent.setFixedWidth(48)
                if self.displayMode == NavigationDisplayMode.MINIMAL:
                    self.hide()
                else:
                    self.show()
            elif self.displayMode == NavigationDisplayMode.MINIMAL:
                self.hide()

            self.displayModeChanged.emit(self.displayMode)
        elif self.displayMode == NavigationDisplayMode.EXPAND:
            if self.property('menu'):
                self.setProperty('menu', False)
                self.setStyle(QApplication.style())
            if self._parent is not None and not self._parent.isWindow():
                if self.parent() is not self._parent:
                    self.setParent(self._parent)
                self.move(0, 0)
                if self._parent.height() > 0:
                    self.setFixedHeight(self._parent.height())
                self._parent.setFixedWidth(self.width())
                self.show()

    def _onExpandValueChanged(self):
        """ update window when animation runs to prevent ghosting in acrylic mode """
        window = self.window()
        if hasattr(window, 'isAcrylicEffectEnabled') and window.isAcrylicEffectEnabled():
            window.update()

    def _setWidgetCompacted(self, isCompacted: bool):
        """ set whether the navigation widget is compacted """
        for item in self.findChildren(NavigationWidget):
            item.setCompacted(isCompacted)

    def layoutMinHeight(self):
        th = self.topLayout.minimumSize().height()
        bh = self.bottomLayout.minimumSize().height()
        sh = sum(w.height() for w in self.findChildren(NavigationSeparator))
        spacing = self.topLayout.count() * self.topLayout.spacing()
        spacing += self.bottomLayout.count() * self.bottomLayout.spacing()
        return 36 + th + bh + sh + spacing

    def _canDrawAcrylic(self):
        if not effects_allowed(self):
            return False

        # avoid nested blur when top-level window is already acrylic
        if effective_material(self) == 'acrylic':
            return False

        window = self.window()
        if hasattr(window, 'isAcrylicEffectEnabled') and window.isAcrylicEffectEnabled():
            return False

        return self.acrylicBrush.isAvailable() and self.isAcrylicEnabled()

    def paintEvent(self, e):
        if self.displayMode != NavigationDisplayMode.MENU:
            if (is_high_contrast(self) or bool(self.property("filledSidebar"))) and not has_user_custom_qss(self):
                spec = surface_spec(self, SurfaceRole.NAV, SurfaceState.NORMAL)
                painter = QPainter(self)
                painter.setPen(Qt.NoPen)
                painter.setBrush(spec.background)
                painter.drawRect(self.rect())
                painter.setPen(QPen(spec.border, spec.borderWidth))
                painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
                return
            return super().paintEvent(e)

        if self._canDrawAcrylic():
            path = QPainterPath()
            path.setFillRule(Qt.WindingFill)
            path.addRoundedRect(0, 1, self.width() - 1, self.height() - 1, 7, 7)
            path.addRect(0, 1, 8, self.height() - 1)
            self.acrylicBrush.setClipPath(path)

            self._updateAcrylicColor()
            self.acrylicBrush.paint()
            return super().paintEvent(e)

        if has_user_custom_qss(self):
            return super().paintEvent(e)

        # Solid / high-contrast / fallback overlay panel with crisp border and opaque fill
        spec = surface_spec(self, SurfaceRole.POPUP, SurfaceState.NORMAL)
        bg = QColor(spec.background)
        if bg.alpha() < 255:
            bg.setAlpha(255)
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        bw = float(spec.borderWidth)
        inset = bw / 2.0
        path = QPainterPath()
        path.setFillRule(Qt.WindingFill)
        path.addRoundedRect(
            QRectF(0.0, inset, self.width() - inset, self.height() - bw), 7.0, 7.0
        )
        path.addRect(QRectF(0.0, inset, 8.0, self.height() - bw))
        simplified = path.simplified()
        painter.setPen(QPen(spec.border, bw))
        painter.setBrush(bg)
        painter.drawPath(simplified)



class NavigationItemLayout(QVBoxLayout):
    """ Navigation layout """

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        for i in range(self.count()):
            item = self.itemAt(i)
            if isinstance(item.widget(), NavigationSeparator):
                geo = item.geometry()
                item.widget().setGeometry(0, geo.y(), geo.width(), geo.height())

