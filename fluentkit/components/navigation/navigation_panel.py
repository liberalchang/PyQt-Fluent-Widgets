# coding:utf-8
from enum import Enum
import math
from typing import Optional, Union

from PySide6.QtCore import Qt, QPropertyAnimation, QRect, QRectF, QSize, QEvent, QEasingCurve, Signal, QPoint, QTimer
from PySide6.QtGui import QResizeEvent, QIcon, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFrame, QApplication, QHBoxLayout,
                               QBoxLayout, QGridLayout, QSizePolicy, QStackedWidget)
try:
    from shiboken6 import isValid as _is_valid_qobject
except Exception:
    def _is_valid_qobject(obj) -> bool:
        return obj is not None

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
        self._isNavInterfaceParent: Optional[bool] = None
        self._menuOriginState: Optional[dict] = None
        self._isMenuButtonVisible = True
        self._isCollapsible = True
        self._isAcrylicEnabled = False
        
        # 自动伸缩相关属性
        self._isAutoResizeEnabled = False
        self._hasCustomAutoResizeRange = False
        self._autoResizeCollapseWidth = self.DEFAULT_MINIMUM_EXPAND_WIDTH - self.AUTO_RESIZE_DEFAULT_HYSTERESIS
        self._autoResizeExpandWidth = self.DEFAULT_MINIMUM_EXPAND_WIDTH
        self._lastAutoResizeWidth: Optional[int] = None
        self._isAutoDetectContentMinimumWidthEnabled = False
        self._lastAutoResizeRange: Optional[tuple] = None
        self._autoResizeRefreshScheduled = False
        self._inAutoResizeRefresh = False

        # 自动计算展开宽度相关属性与增量缓存
        self._isAutoExpandWidthEnabled = False
        self._autoExpandWidthDirty = False
        self._autoExpandSyncScheduled = False
        self._cachedAutoExpandWidth = self.DEFAULT_EXPAND_WIDTH
        self._cachedMaxItemWidth = 0.0
        self._widgetWidthCache = {}
        self._lastAppliedItemExpandWidth: Optional[int] = None
        self._headers = []
        self._separators = []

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
            self._widgetWidthCache.clear()
            self._autoExpandWidthDirty = True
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

    def _navigationInterfaceParent(self) -> Optional[QWidget]:
        if self._parent is None or not _is_valid_qobject(self._parent) or self._parent.isWindow():
            return None
        if self._isNavInterfaceParent is None:
            from .navigation_interface import NavigationInterface
            self._isNavInterfaceParent = isinstance(self._parent, NavigationInterface)
        return self._parent if self._isNavInterfaceParent else None

    @staticmethod
    def _findContainingLayout(layout, widget: QWidget):
        if layout is None or not _is_valid_qobject(layout):
            return None, -1
        idx = layout.indexOf(widget)
        if idx >= 0:
            return layout, idx
        for i in range(layout.count()):
            item = layout.itemAt(i)
            child_layout = item.layout() if item is not None else None
            if child_layout is not None:
                found_layout, found_idx = NavigationPanel._findContainingLayout(child_layout, widget)
                if found_layout is not None:
                    return found_layout, found_idx
        return None, -1

    @staticmethod
    def _isLayoutInHierarchy(root_layout, target_layout) -> bool:
        if root_layout is None or not _is_valid_qobject(root_layout):
            return False
        if root_layout is target_layout:
            return True
        for i in range(root_layout.count()):
            item = root_layout.itemAt(i)
            child_layout = item.layout() if item is not None else None
            if child_layout is not None and NavigationPanel._isLayoutInHierarchy(child_layout, target_layout):
                return True
        return False

    def _isManagedByParentLayout(self) -> bool:
        if self._parent is None or not _is_valid_qobject(self._parent) or self._parent.isWindow():
            return False
        if self._navigationInterfaceParent() is not None:
            return False
        if self.parent() is not self._parent:
            return False
        containing, _ = self._findContainingLayout(self._parent.layout(), self)
        return containing is not None

    def _releaseOwnWidthConstraint(self):
        self.setMinimumWidth(0)
        self.setMaximumWidth(16777215)

    def _saveMenuOriginState(self):
        if (
            self._parent is None
            or not _is_valid_qobject(self._parent)
            or self._parent.isWindow()
            or self.parent() is not self._parent
            or self._menuOriginState is not None
        ):
            return
        state = {"local_pos": self.pos(), "layout": None}
        if self._navigationInterfaceParent() is None:
            layout, idx = self._findContainingLayout(self._parent.layout(), self)
            if layout is not None and idx >= 0:
                item = layout.itemAt(idx)
                alignment = item.alignment() if item is not None else Qt.Alignment()
                stretch = layout.stretch(idx) if isinstance(layout, QBoxLayout) else 0
                grid_pos = layout.getItemPosition(idx) if isinstance(layout, QGridLayout) else None
                state["layout"] = (layout, idx, stretch, alignment, grid_pos)
        self._menuOriginState = state

    def _restoreFromMenuToParent(
        self,
        mode: NavigationDisplayMode,
        target_width: Optional[int] = None,
        animating: bool = False,
    ):
        nav_if = self._navigationInterfaceParent()
        state = self._menuOriginState
        self._menuOriginState = None

        if nav_if is not None:
            if self.parent() is not nav_if:
                self.setParent(nav_if)
            self.move(0, 0)
            if mode == NavigationDisplayMode.EXPAND:
                if nav_if.height() > 0:
                    self.setFixedHeight(nav_if.height())
                nav_if.setFixedWidth(int(target_width if target_width is not None else self.width()))
                self.show()
            else:
                if nav_if.height() > 0:
                    self.resize(48, nav_if.height())
                nav_if.setFixedWidth(48)
                if mode == NavigationDisplayMode.MINIMAL:
                    self.hide()
                else:
                    self.show()
            return

        if self._parent is not None and _is_valid_qobject(self._parent) and not self._parent.isWindow():
            reparented = self.parent() is not self._parent
            if reparented:
                self.setParent(self._parent)

            restored_to_layout = False
            layout_info = state["layout"] if state is not None else None
            if layout_info is not None:
                layout, idx, stretch, alignment, grid_pos = layout_info
                if _is_valid_qobject(layout) and self._isLayoutInHierarchy(self._parent.layout(), layout):
                    if layout.indexOf(self) < 0:
                        if isinstance(layout, QBoxLayout):
                            layout.insertWidget(min(idx, layout.count()), self, stretch, alignment)
                        elif isinstance(layout, QGridLayout) and grid_pos is not None:
                            r, c, rs, cs = grid_pos
                            layout.addWidget(self, r, c, rs, cs, alignment)
                        else:
                            layout.addWidget(self)
                    restored_to_layout = True
            elif reparented and state is not None:
                self.move(state["local_pos"])

            in_layout = restored_to_layout or self._isManagedByParentLayout()
            if in_layout:
                if mode == NavigationDisplayMode.EXPAND:
                    if animating:
                        self._releaseOwnWidthConstraint()
                    else:
                        self.setFixedWidth(int(target_width if target_width is not None else self.width()))
                else:
                    self.setFixedWidth(48)
                self.updateGeometry()
                if self._parent.layout() is not None:
                    self._parent.layout().activate()

            if mode == NavigationDisplayMode.MINIMAL:
                self.hide()
            else:
                self.show()
        elif mode == NavigationDisplayMode.MINIMAL:
            self.hide()

    @staticmethod
    def _isHorizontalBoxLayout(layout) -> bool:
        return isinstance(layout, QBoxLayout) and layout.direction() in (
            QBoxLayout.LeftToRight,
            QBoxLayout.RightToLeft,
        )

    @staticmethod
    def _hasOtherNonEmptyItem(layout, skip_idx: int = -1) -> bool:
        for i in range(layout.count()):
            if i == skip_idx:
                continue
            item = layout.itemAt(i)
            if item is not None and not item.isEmpty():
                return True
        return False

    @staticmethod
    def _findLayoutChainForWidget(layout, widget: QWidget):
        if layout is None or not _is_valid_qobject(layout):
            return None
        idx = layout.indexOf(widget)
        if idx >= 0:
            return [(layout, idx)]
        for i in range(layout.count()):
            item = layout.itemAt(i)
            sub = item.layout() if item is not None else None
            if sub is not None:
                sub_chain = NavigationPanel._findLayoutChainForWidget(sub, widget)
                if sub_chain is not None:
                    return [(layout, i)] + sub_chain
        return None

    @staticmethod
    def _findLayoutChainForLayout(root_layout, target_layout):
        if root_layout is None or not _is_valid_qobject(root_layout):
            return None
        if root_layout is target_layout:
            return []
        for i in range(root_layout.count()):
            item = root_layout.itemAt(i)
            sub = item.layout() if item is not None else None
            if sub is not None:
                if sub is target_layout:
                    return [(root_layout, i)]
                sub_chain = NavigationPanel._findLayoutChainForLayout(sub, target_layout)
                if sub_chain is not None:
                    return [(root_layout, i)] + sub_chain
        return None

    @staticmethod
    def _hiddenWidgetMinWidth(wid: QWidget) -> int:
        if wid is None or not _is_valid_qobject(wid):
            return 0
        sp = wid.sizePolicy()
        if wid.isHidden() and not sp.retainSizeWhenHidden():
            return 0
        max_w = wid.maximumWidth()
        mw = wid.minimumWidth()
        if mw > 0:
            return min(max_w, mw)
        if sp.horizontalPolicy() == QSizePolicy.Ignored:
            return 0
        view = getattr(wid, "view", None)
        if isinstance(view, QStackedWidget):
            v_mw = view.minimumWidth()
            v_min = (
                min(view.maximumWidth(), v_mw)
                if v_mw > 0
                else max(0, view.minimumSizeHint().width())
            )
            cm = wid.contentsMargins()
            lay = wid.layout()
            lm = lay.contentsMargins() if lay is not None else None
            extra = (lm.left() + lm.right()) if lm is not None else 0
            return min(max_w, cm.left() + cm.right() + extra + v_min)
        return min(max_w, max(0, wid.minimumSizeHint().width()))

    @staticmethod
    def _hiddenBoxNonNavWidth(layout: QBoxLayout, skip_idx: int = -1, count_skipped_slot: bool = True) -> int:
        is_horiz = NavigationPanel._isHorizontalBoxLayout(layout)
        m = layout.contentsMargins()
        sp = max(0, layout.spacing())
        total = 0
        max_w = 0
        visible_items = 1 if (skip_idx >= 0 and count_skipped_slot) else 0
        for i in range(layout.count()):
            if i == skip_idx:
                continue
            item = layout.itemAt(i)
            if item is None:
                continue
            sub = item.layout()
            if sub is not None:
                if item.isEmpty():
                    continue
                if isinstance(sub, QBoxLayout):
                    w_item = NavigationPanel._hiddenBoxNonNavWidth(sub, skip_idx=-1, count_skipped_slot=False)
                else:
                    w_item = max(0, sub.minimumSize().width())
                visible_items += 1
            else:
                wid = item.widget()
                if wid is not None:
                    if wid.isHidden() and not wid.sizePolicy().retainSizeWhenHidden():
                        continue
                    w_item = NavigationPanel._hiddenWidgetMinWidth(wid)
                    visible_items += 1
                else:
                    # QSpacerItem.isEmpty() is always True yet still contributes its fixed minimum width
                    # without adding inter-item layout spacing.
                    w_item = max(0, item.minimumSize().width())
                    if w_item <= 0 and item.isEmpty():
                        continue
                    if not item.isEmpty():
                        visible_items += 1
            if is_horiz:
                total += w_item
            elif w_item > max_w:
                max_w = w_item
        if is_horiz:
            gaps = max(0, visible_items - 1) * sp
            return m.left() + m.right() + total + gaps
        return m.left() + m.right() + max_w

    def _contentMinimumWidth(self) -> Optional[int]:
        """ Derive horizontal non-navigation minimum width C from Qt layout minimum sizes. """
        window = self.window()
        if window is None or not _is_valid_qobject(window):
            return None

        nav_if = self._navigationInterfaceParent()
        if nav_if is not None:
            nav_widget = nav_if
            host_widget = nav_if.parentWidget()
            saved_layout = None
        else:
            nav_widget = self
            if self.parent() is self._parent:
                host_widget = self.parentWidget()
                saved_layout = None
            else:
                host_widget = (
                    self._parent
                    if (self._parent is not None and _is_valid_qobject(self._parent))
                    else None
                )
                layout_info = self._menuOriginState.get("layout") if self._menuOriginState else None
                saved_layout = (
                    layout_info[0]
                    if (layout_info is not None and _is_valid_qobject(layout_info[0]))
                    else None
                )

        if host_widget is None or not _is_valid_qobject(host_widget):
            return None

        is_hidden = not window.isVisible()
        total_c = 0
        found_horizontal = False
        cur_widget = nav_widget
        cur_host = host_widget
        pending_saved_layout = saved_layout

        while cur_host is not None and _is_valid_qobject(cur_host):
            host_layout = cur_host.layout()
            if host_layout is None or not _is_valid_qobject(host_layout):
                return None

            if pending_saved_layout is not None:
                chain = self._findLayoutChainForLayout(host_layout, pending_saved_layout)
                if chain is None:
                    return None
                leaf = pending_saved_layout
                if self._isHorizontalBoxLayout(leaf):
                    found_horizontal = True
                    if is_hidden:
                        leaf_c = self._hiddenBoxNonNavWidth(leaf, skip_idx=-1, count_skipped_slot=False)
                        if self._hasOtherNonEmptyItem(leaf):
                            sp = leaf.spacing()
                            if sp > 0:
                                leaf_c += sp
                    else:
                        leaf_c = max(0, leaf.minimumSize().width())
                        if self._hasOtherNonEmptyItem(leaf):
                            sp = leaf.spacing()
                            if sp > 0:
                                leaf_c += sp
                    total_c += leaf_c
                elif isinstance(leaf, QGridLayout) and leaf.columnCount() > 1:
                    found_horizontal = True
                    leaf_c = max(0, leaf.minimumSize().width())
                    if self._hasOtherNonEmptyItem(leaf):
                        hsp = leaf.horizontalSpacing()
                        if hsp > 0:
                            leaf_c += hsp
                    total_c += leaf_c
                else:
                    m = leaf.contentsMargins()
                    total_c += m.left() + m.right()
                pending_saved_layout = None
            else:
                chain = self._findLayoutChainForWidget(host_layout, cur_widget)
                if chain is None:
                    return None

            for lay, idx in reversed(chain):
                item = lay.itemAt(idx)
                if item is None:
                    return None
                if self._isHorizontalBoxLayout(lay):
                    found_horizontal = True
                    if is_hidden:
                        part = self._hiddenBoxNonNavWidth(lay, skip_idx=idx, count_skipped_slot=True)
                    else:
                        part = max(0, lay.minimumSize().width() - item.minimumSize().width())
                        if item.isEmpty() and self._hasOtherNonEmptyItem(lay, idx):
                            sp = lay.spacing()
                            if sp > 0:
                                part += sp
                    total_c += part
                elif isinstance(lay, QGridLayout) and lay.columnCount() > 1:
                    found_horizontal = True
                    part = max(0, lay.minimumSize().width() - item.minimumSize().width())
                    if item.isEmpty() and self._hasOtherNonEmptyItem(lay, idx):
                        hsp = lay.horizontalSpacing()
                        if hsp > 0:
                            part += hsp
                    total_c += part
                else:
                    m = lay.contentsMargins()
                    total_c += m.left() + m.right()

            cm = cur_host.contentsMargins()
            total_c += cm.left() + cm.right()

            if cur_host is window or cur_host.isWindow():
                break
            cur_widget = cur_host
            cur_host = cur_host.parentWidget()

        return total_c if found_horizontal else None

    def _baseExpandModeThreshold(self) -> int:
        """ Default minimum window width where expand() enters side-by-side EXPAND mode. """
        return self.minimumExpandWidth + self.effectiveExpandWidth() - self.DEFAULT_EXPAND_WIDTH

    def _expandModeThreshold(self) -> int:
        """ Minimum window width where expand() enters side-by-side EXPAND mode. """
        base_threshold = self._baseExpandModeThreshold()
        if not self._isAutoDetectContentMinimumWidthEnabled:
            return base_threshold
        content_min = self._contentMinimumWidth()
        if content_min is None:
            return base_threshold
        content_floor = self.effectiveExpandWidth() + content_min
        if self._isAutoResizeEnabled and self._isCollapsible:
            content_floor += 1
        return max(base_threshold, content_floor)

    def setAutoDetectContentMinimumWidthEnabled(self, enabled: bool = True):
        """ Enable or disable automatic detection of horizontal non-navigation content minimum width.

        When enabled, effective auto-resize thresholds and side-by-side expand checks
        account for the layout's horizontal non-navigation minimum width C so side-by-side
        expansion never traps the window at W + C or stretches a narrow window.
        """
        enabled = bool(enabled)
        if self._isAutoDetectContentMinimumWidthEnabled == enabled:
            return
        old_range = self._lastAutoResizeRange
        if old_range is None and self._isAutoResizeEnabled:
            old_range = self.getAutoResizeRange()
        self._isAutoDetectContentMinimumWidthEnabled = enabled
        if self._isAutoResizeEnabled:
            self._refreshAutoResizeForRangeChange(old_range=old_range)

    def isAutoDetectContentMinimumWidthEnabled(self) -> bool:
        """ Return whether content minimum width auto-detection is enabled. """
        return self._isAutoDetectContentMinimumWidthEnabled

    def setAutoExpandWidthEnabled(self, enabled: bool = True):
        """ Enable or disable automatic expand width calculation from navigation items. """
        enabled = bool(enabled)
        old_range = self._lastAutoResizeRange
        if old_range is None and self._isAutoResizeEnabled and self._isAutoDetectContentMinimumWidthEnabled:
            old_range = self.getAutoResizeRange()
        self._isAutoExpandWidthEnabled = enabled
        if self._isAutoExpandWidthEnabled:
            self._autoExpandWidthDirty = True
            self._updateAutoExpandWidth()
            if self._isAutoResizeEnabled:
                if self._isAutoDetectContentMinimumWidthEnabled:
                    self._refreshAutoResizeForRangeChange(old_range=old_range)
                elif self.window() is not None:
                    self._lastAutoResizeWidth = None
                    self._checkAutoResize(self.window().width())

    def isAutoExpandWidthEnabled(self) -> bool:
        """ Return whether automatic expand width calculation is enabled. """
        return self._isAutoExpandWidthEnabled

    def effectiveExpandWidth(self) -> int:
        """ Return the currently effective expand width. """
        if self._isAutoExpandWidthEnabled:
            if self._autoExpandWidthDirty:
                new_width = self._recomputeAutoExpandWidth()
                self.expandWidth = new_width
            return self._cachedAutoExpandWidth
        return int(self.expandWidth)

    def _clampAutoExpandWidth(self, max_item_width: float) -> int:
        if max_item_width <= 0:
            return self.DEFAULT_EXPAND_WIDTH
        # 10 = panel-to-item width delta (4+4 layout margins + 2px breathing),
        # 8 = safety margin for text rendering and hover scrollbar overlap.
        width = int(math.ceil(max_item_width + 18.0))
        return max(self.MIN_AUTO_EXPAND_WIDTH, min(self.MAX_AUTO_EXPAND_WIDTH, width))

    def _measureWidgetWidth(self, w: NavigationWidget) -> float:
        if not _is_valid_qobject(w) or getattr(w, "_navPendingDelete", False):
            return 0.0

        if isinstance(w, (NavigationToolButton, NavigationSeparator)):
            return 0.0

        if isinstance(w, NavigationTreeWidget):
            item = w.itemWidget
            if not _is_valid_qobject(item) or getattr(item, "_navPendingDelete", False):
                return 0.0
            text = item.text()
            if not text:
                return 0.0
            m = item._margins()
            left = (44.0 + m.left()) if not item.icon().isNull() else (16.0 + m.left())
            right_pad = 13.0 + m.right()
            tw = QFontMetrics(item.font()).horizontalAdvance(text)
            return left + tw + right_pad

        if isinstance(w, NavigationTreeItem) and isinstance(w.parentWidget(), NavigationTreeWidget):
            return 0.0

        if isinstance(w, NavigationItemHeader):
            text = w.text()
            if not text:
                return 0.0
            tw = QFontMetrics(w.font()).horizontalAdvance(text)
            return 16.0 + tw + 16.0

        if isinstance(w, NavigationUserCard):
            title = w.title()
            subtitle = w.subtitle()
            if not title and not subtitle:
                return 0.0
            title_w = QFontMetrics(getFont(w._titleSize, QFont.Bold)).horizontalAdvance(title) if title else 0
            sub_w = QFontMetrics(getFont(w._subtitleSize)).horizontalAdvance(subtitle) if subtitle else 0
            # Expanded avatar radius=32 (diameter 64) + left margin 16 + gap 12 = 92, right pad 16.
            return 92.0 + max(title_w, sub_w) + 16.0

        if isinstance(w, NavigationAvatarWidget):
            name = w.name
            if not name:
                return 0.0
            tw = QFontMetrics(w.font()).horizontalAdvance(name)
            return 44.0 + tw + 13.0

        if isinstance(w, NavigationPushButton):
            text = w.text()
            if not text:
                return 0.0
            m = w._margins()
            left = (44.0 + m.left()) if not w.icon().isNull() else (16.0 + m.left())
            right_pad = 13.0 + m.right()
            tw = QFontMetrics(w.font()).horizontalAdvance(text)
            return left + tw + right_pad

        return 0.0

    def _connectWidgetWidthSignal(self, w: NavigationWidget):
        if not _is_valid_qobject(w) or getattr(w, "_navWidthSignalConnected", False):
            return
        sig = getattr(w, "_contentWidthChanged", None)
        if sig is not None:
            sig.connect(self._onItemContentWidthChanged)
            w._navWidthSignalConnected = True

    def _onItemContentWidthChanged(self):
        sender = self.sender()
        if sender is not None:
            self._widgetWidthCache.pop(id(sender), None)
        self._autoExpandWidthDirty = True
        if self._isAutoExpandWidthEnabled:
            self._scheduleAutoExpandSync()

    def _onHeaderDestroyed(self):
        self._autoExpandWidthDirty = True
        if self._isAutoExpandWidthEnabled:
            self._scheduleAutoExpandSync()

    def _scheduleAutoExpandSync(self):
        if self._autoExpandSyncScheduled:
            return
        self._autoExpandSyncScheduled = True
        QTimer.singleShot(0, self._flushScheduledAutoExpandWidth)

    def _flushScheduledAutoExpandWidth(self):
        self._autoExpandSyncScheduled = False
        if not _is_valid_qobject(self) or not self._isAutoExpandWidthEnabled:
            return
        self._updateAutoExpandWidth()

    def _iterTrackedWidgets(self):
        seen = set()

        def _walk_tree(node):
            if not _is_valid_qobject(node) or getattr(node, "_navPendingDelete", False):
                return
            nid = id(node)
            if nid in seen:
                return
            seen.add(nid)
            self._connectWidgetWidthSignal(node)
            yield node
            if isinstance(node, NavigationTreeWidget):
                for child in node.treeChildren:
                    yield from _walk_tree(child)

        for item in self.items.values():
            yield from _walk_tree(item.widget)

        alive_headers = []
        for h in self._headers:
            if not _is_valid_qobject(h) or getattr(h, "_navPendingDelete", False) or h.parent() is None:
                continue
            alive_headers.append(h)
            hid = id(h)
            if hid not in seen:
                seen.add(hid)
                self._connectWidgetWidthSignal(h)
                yield h
        self._headers = alive_headers

    def _measureSubtreeIntoCache(self, widget: NavigationWidget) -> float:
        if not _is_valid_qobject(widget) or getattr(widget, "_navPendingDelete", False):
            return 0.0
        self._connectWidgetWidthSignal(widget)
        max_w = self._measureWidgetWidth(widget)
        self._widgetWidthCache[id(widget)] = max_w
        if isinstance(widget, NavigationTreeWidget):
            for child in widget.treeChildren:
                cw = self._measureSubtreeIntoCache(child)
                if cw > max_w:
                    max_w = cw
        return max_w

    def _recomputeAutoExpandWidth(self) -> int:
        max_item_width = 0.0
        active_ids = set()
        for w in self._iterTrackedWidgets():
            wid = id(w)
            active_ids.add(wid)
            cached = self._widgetWidthCache.get(wid)
            if cached is None:
                cached = self._measureWidgetWidth(w)
                self._widgetWidthCache[wid] = cached
            if cached > max_item_width:
                max_item_width = cached

        if len(self._widgetWidthCache) > len(active_ids):
            for wid in list(self._widgetWidthCache.keys()):
                if wid not in active_ids:
                    self._widgetWidthCache.pop(wid, None)

        self._cachedMaxItemWidth = max_item_width
        self._cachedAutoExpandWidth = self._clampAutoExpandWidth(max_item_width)
        self._autoExpandWidthDirty = False
        return self._cachedAutoExpandWidth

    def _calculateAutoExpandWidth(self) -> int:
        """ Measure registered navigation items and compute a suitable panel expand width. """
        return self._recomputeAutoExpandWidth()

    def _applyItemExpandWidth(self, panel_width: int, widget: Optional[NavigationWidget] = None):
        """ Apply per-instance expand width to one or all items belonging to this panel. """
        item_width = max(40, int(panel_width) - 10)
        if widget is not None:
            if _is_valid_qobject(widget) and not getattr(widget, "_navPendingDelete", False):
                widget.setExpandWidth(item_width)
            return
        if self._lastAppliedItemExpandWidth == item_width:
            return
        self._lastAppliedItemExpandWidth = item_width
        for item in self.items.values():
            w = item.widget
            if _is_valid_qobject(w) and not getattr(w, "_navPendingDelete", False):
                w.setExpandWidth(item_width)
        alive_headers = []
        for h in self._headers:
            if _is_valid_qobject(h) and not getattr(h, "_navPendingDelete", False):
                h.setExpandWidth(item_width)
                alive_headers.append(h)
        self._headers = alive_headers
        alive_seps = []
        for s in self._separators:
            if _is_valid_qobject(s) and not getattr(s, "_navPendingDelete", False):
                s.setExpandWidth(item_width)
                alive_seps.append(s)
        self._separators = alive_seps

    def _syncExpandedWidth(self, new_width: int):
        """ Sync expanded panel, dedicated NavigationInterface or layout width, and running expand animation. """
        if self.displayMode not in (NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU):
            return

        is_running = self.expandAni.state() == QPropertyAnimation.Running
        if is_running:
            if bool(self.expandAni.property('expand')):
                end_rect = self.expandAni.endValue()
                if isinstance(end_rect, QRect) and end_rect.width() != new_width:
                    self.expandAni.setEndValue(
                        QRect(end_rect.topLeft(), QSize(new_width, end_rect.height()))
                    )
                    if self.displayMode == NavigationDisplayMode.MENU and self._canDrawAcrylic():
                        self.acrylicBrush.grabImage(
                            QRect(self.mapToGlobal(QPoint()), QSize(new_width, self.height()))
                        )
            return

        if self.width() != new_width:
            if self.displayMode == NavigationDisplayMode.EXPAND and self._isManagedByParentLayout():
                self.setFixedWidth(new_width)
            self.resize(new_width, self.height())
            if self.displayMode == NavigationDisplayMode.EXPAND:
                nav_if = self._navigationInterfaceParent()
                if nav_if is not None and self.parent() is nav_if:
                    nav_if.setFixedWidth(new_width)
                elif self._isManagedByParentLayout():
                    self.updateGeometry()
                    if self._parent.layout() is not None:
                        self._parent.layout().activate()
            elif self.displayMode == NavigationDisplayMode.MENU and self._canDrawAcrylic():
                self.acrylicBrush.grabImage(
                    QRect(self.mapToGlobal(QPoint()), QSize(new_width, self.height()))
                )

    def _onWidgetAddedForAutoWidth(self, widget: NavigationWidget, parentWidget: Optional[NavigationWidget] = None):
        self._connectWidgetWidthSignal(widget)
        if isinstance(widget, NavigationTreeWidget):
            for child in widget.treeChildren:
                self._connectWidgetWidthSignal(child)

        if not self._isAutoExpandWidthEnabled:
            self._autoExpandWidthDirty = True
            self._applyItemExpandWidth(self.expandWidth, widget)
            return

        if self._autoExpandWidthDirty:
            self._applyItemExpandWidth(self.expandWidth, widget)
            self._updateAutoExpandWidth()
            return

        added_max = self._measureSubtreeIntoCache(widget)
        if (
            parentWidget is not None
            and _is_valid_qobject(parentWidget)
            and not getattr(parentWidget, "_navPendingDelete", False)
        ):
            pw_w = self._measureWidgetWidth(parentWidget)
            self._widgetWidthCache[id(parentWidget)] = pw_w
            if pw_w > added_max:
                added_max = pw_w

        if added_max > self._cachedMaxItemWidth:
            self._cachedMaxItemWidth = added_max

        new_width = self._clampAutoExpandWidth(self._cachedMaxItemWidth)
        prev_width = self.expandWidth
        track_range = (
            new_width != prev_width
            and self._isAutoResizeEnabled
            and self._isAutoDetectContentMinimumWidthEnabled
        )
        old_range = self._lastAutoResizeRange
        if track_range and old_range is None:
            old_range = self.getAutoResizeRange()
        self._cachedAutoExpandWidth = new_width
        self.expandWidth = new_width

        self._applyItemExpandWidth(new_width, widget)
        if new_width != prev_width or self._lastAppliedItemExpandWidth != max(40, new_width - 10):
            self._applyItemExpandWidth(new_width)
        if track_range:
            new_range = self.getAutoResizeRange()
            if self._shouldCollapseOnRangeChange(old_range, new_range):
                self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
                return
            self._syncExpandedWidth(new_width)
            self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
            return
        self._syncExpandedWidth(new_width)

    def _updateAutoExpandWidth(self, resizeIfExpanded: bool = True) -> int:
        if not self._isAutoExpandWidthEnabled:
            return int(self.expandWidth)

        track_range = (
            resizeIfExpanded
            and self._isAutoResizeEnabled
            and self._isAutoDetectContentMinimumWidthEnabled
        )
        old_range = self._lastAutoResizeRange
        if track_range and old_range is None:
            old_range = self.getAutoResizeRange()

        if self._autoExpandWidthDirty:
            new_width = self._recomputeAutoExpandWidth()
        else:
            new_width = self._cachedAutoExpandWidth

        self.expandWidth = new_width
        self._applyItemExpandWidth(new_width)
        if resizeIfExpanded:
            if track_range:
                new_range = self.getAutoResizeRange()
                if self._shouldCollapseOnRangeChange(old_range, new_range):
                    self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
                    return new_width
                self._syncExpandedWidth(new_width)
                self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
                return new_width
            self._syncExpandedWidth(new_width)
        return new_width

    def _shouldCollapseOnRangeChange(self, old_range: Optional[tuple], new_range: tuple) -> bool:
        if (
            not self._isAutoResizeEnabled
            or not self._isAutoDetectContentMinimumWidthEnabled
            or not self._isCollapsible
            or old_range == new_range
        ):
            return False
        window = self.window()
        if window is None or not _is_valid_qobject(window) or not window.isVisible():
            return False
        is_running = self.expandAni.state() == QPropertyAnimation.Running
        is_expanding = is_running and bool(self.expandAni.property('expand'))
        if self.displayMode != NavigationDisplayMode.EXPAND and not (
            is_expanding and self.displayMode != NavigationDisplayMode.MENU
        ):
            return False
        return window.width() < new_range[0]

    def _applyAutoResizeRangeChange(
        self,
        old_range: Optional[tuple],
        new_range: tuple,
        window_width: int,
    ):
        if not self._isAutoResizeEnabled or self._inAutoResizeRefresh or window_width <= 0:
            return

        new_collapse, new_expand = new_range
        old_expand = old_range[1] if old_range is not None else None

        is_running = self.expandAni.state() == QPropertyAnimation.Running
        is_expanding = is_running and bool(self.expandAni.property('expand'))
        is_collapsing = is_running and not bool(self.expandAni.property('expand'))

        self._inAutoResizeRefresh = True
        try:
            if window_width < new_collapse:
                if self._isCollapsible and (
                    self.displayMode == NavigationDisplayMode.EXPAND
                    or (is_expanding and self.displayMode != NavigationDisplayMode.MENU)
                ):
                    self.collapse()
            elif window_width >= new_expand:
                if (
                    (old_expand is None or window_width < old_expand)
                    and (not self.isMinimalEnabled or not self._isCollapsible)
                    and (
                        self.displayMode in (
                            NavigationDisplayMode.COMPACT,
                            NavigationDisplayMode.MINIMAL,
                            NavigationDisplayMode.MENU,
                        )
                        or is_collapsing
                    )
                ):
                    self.expand()
        finally:
            self._inAutoResizeRefresh = False

    def _refreshAutoResizeForRangeChange(
        self,
        old_range: Optional[tuple] = None,
        new_range: Optional[tuple] = None,
    ):
        if not self._isAutoResizeEnabled or self._inAutoResizeRefresh:
            return
        window = self.window()
        if window is None or not _is_valid_qobject(window) or not window.isVisible():
            return
        w = window.width()
        if w <= 0:
            return
        prev_range = old_range if old_range is not None else self._lastAutoResizeRange
        resolved_range = new_range if new_range is not None else self.getAutoResizeRange()
        self._lastAutoResizeRange = resolved_range
        if prev_range == resolved_range:
            return
        self._applyAutoResizeRangeChange(prev_range, resolved_range, w)

    def _scheduleAutoResizeRefresh(self):
        if self._autoResizeRefreshScheduled or self._inAutoResizeRefresh:
            return
        self._autoResizeRefreshScheduled = True
        QTimer.singleShot(0, self._flushAutoResizeRefresh)

    def _flushAutoResizeRefresh(self):
        self._autoResizeRefreshScheduled = False
        if not _is_valid_qobject(self):
            return
        if not (self._isAutoResizeEnabled and self._isAutoDetectContentMinimumWidthEnabled):
            return
        self._refreshAutoResizeForRangeChange()

    def setAutoResizeEnabled(self, enabled: bool):
        """ 设置是否启用自动伸缩功能 """
        self._isAutoResizeEnabled = bool(enabled)
        self._lastAutoResizeWidth = None
        self._lastAutoResizeRange = None
        if self._isAutoResizeEnabled and self.window() is not None:
            if self._isAutoDetectContentMinimumWidthEnabled and not self.window().isVisible():
                return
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
        
        track_range = self._isAutoResizeEnabled and self._isAutoDetectContentMinimumWidthEnabled
        old_range = self._lastAutoResizeRange
        if track_range and old_range is None:
            old_range = self.getAutoResizeRange()
        self._hasCustomAutoResizeRange = True
        self._autoResizeCollapseWidth = int(collapse_width)
        self._autoResizeExpandWidth = int(expand_width)
        self._lastAutoResizeWidth = None
        if track_range:
            self._refreshAutoResizeForRangeChange(old_range=old_range)

    def isAutoResizeEnabled(self) -> bool:
        """ 是否启用自动伸缩 """
        return self._isAutoResizeEnabled

    def getAutoResizeRange(self) -> tuple:
        """ 获取当前有效的自动伸缩范围 (collapse_width, expand_width) """
        expand_width = self.effectiveExpandWidth()
        base_expand_threshold = self.minimumExpandWidth + expand_width - self.DEFAULT_EXPAND_WIDTH
        content_min = (
            self._contentMinimumWidth()
            if self._isAutoDetectContentMinimumWidthEnabled
            else None
        )

        if content_min is not None:
            expand_mode_threshold = max(base_expand_threshold, expand_width + content_min)
            safe_collapse_floor = expand_width + content_min + 1
        else:
            expand_mode_threshold = base_expand_threshold
            safe_collapse_floor = 0

        if self._hasCustomAutoResizeRange:
            user_collapse = max(0, self._autoResizeCollapseWidth)
            user_expand = self._autoResizeExpandWidth
            if content_min is not None:
                user_hysteresis = max(1, user_expand - user_collapse)
                eff_collapse = max(user_collapse, safe_collapse_floor)
                eff_expand = max(user_expand, expand_mode_threshold, eff_collapse + user_hysteresis)
                return (eff_collapse, eff_expand)
            eff_expand = max(user_expand, expand_mode_threshold)
            eff_collapse = min(user_collapse, eff_expand - 1)
            return (max(0, eff_collapse), eff_expand)

        base_collapse = max(
            self.MIN_AUTO_RESIZE_COLLAPSE_WIDTH,
            base_expand_threshold - self.AUTO_RESIZE_DEFAULT_HYSTERESIS,
        )
        if base_collapse >= base_expand_threshold:
            base_collapse = max(0, base_expand_threshold - 1)

        if content_min is not None:
            eff_collapse = max(base_collapse, safe_collapse_floor)
            hysteresis = (
                self.AUTO_RESIZE_DEFAULT_HYSTERESIS
                if eff_collapse > base_collapse
                else max(1, base_expand_threshold - base_collapse)
            )
            eff_expand = max(base_expand_threshold, expand_mode_threshold, eff_collapse + hysteresis)
            return (max(0, eff_collapse), eff_expand)

        return (base_collapse, base_expand_threshold)

    def _checkAutoResize(self, window_width: int):
        """ 检查是否需要自动伸缩 """
        if not self._isAutoResizeEnabled or self._inAutoResizeRefresh:
            return

        collapse_width, expand_width = self.getAutoResizeRange()
        self._lastAutoResizeRange = (collapse_width, expand_width)

        # 宽进严出策略：
        # - 折叠：窗口宽度 < 折叠阈值时自动折叠（若正在展开动画中，立即反向折叠）
        # - 展开：窗口宽度 >= 展开阈值时进入并排 EXPAND（含从 MENU 覆盖层或折叠动画中切换回 EXPAND）
        # - 中间态：保持当前状态
        is_running = self.expandAni.state() == QPropertyAnimation.Running
        is_expanding = is_running and bool(self.expandAni.property('expand'))
        is_collapsing = is_running and not bool(self.expandAni.property('expand'))

        self._inAutoResizeRefresh = True
        try:
            if window_width < collapse_width:
                if self._isCollapsible and (
                    self.displayMode in (NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU)
                    or is_expanding
                ):
                    self.collapse()
            elif window_width >= expand_width:
                if (not self.isMinimalEnabled or not self._isCollapsible) and (
                    self.displayMode in (
                        NavigationDisplayMode.COMPACT,
                        NavigationDisplayMode.MINIMAL,
                        NavigationDisplayMode.MENU,
                    )
                    or is_collapsing
                ):
                    self.expand()
        finally:
            self._inAutoResizeRefresh = False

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
        parent_widget = None
        if parentRouteKey:
            parent_widget = self.widget(parentRouteKey)
            parent_widget.insertChild(index, widget)
        else:
            self._insertWidgetToLayout(index, widget, position)
        self._onWidgetAddedForAutoWidth(widget, parentWidget=parent_widget)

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
        self._separators.append(separator)
        self._applyItemExpandWidth(self.effectiveExpandWidth(), separator)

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
        self._headers.append(header)
        header.destroyed.connect(self._onHeaderDestroyed)

        # set compacted state based on current display mode
        isCompacted = self.displayMode not in [NavigationDisplayMode.EXPAND, NavigationDisplayMode.MENU]
        self._onWidgetAddedForAutoWidth(header)
        header.setCompacted(isCompacted)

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
        parent_widget = None

        if item.parentRouteKey is not None and item.parentRouteKey in self.items:
            parent_widget = self.widget(item.parentRouteKey)
            parent_widget.removeChild(item.widget)

        removed_widgets = [item.widget]
        if isinstance(item.widget, NavigationTreeWidgetBase):
            for child in item.widget.findChildren(NavigationWidget, options=Qt.FindChildrenRecursively):
                removed_widgets.append(child)
                key = child.property('routeKey')
                if key is None:
                    continue

                self.items.pop(key, None)
                child.deleteLater()
                self.history.remove(key)

        removed_max = 0.0
        for w in removed_widgets:
            w._navPendingDelete = True
            prev_w = self._widgetWidthCache.pop(id(w), None)
            if prev_w is not None and prev_w > removed_max:
                removed_max = prev_w
            if isinstance(w, NavigationTreeWidget) and hasattr(w, "itemWidget"):
                w.itemWidget._navPendingDelete = True
                self._widgetWidthCache.pop(id(w.itemWidget), None)

        if parent_widget is not None:
            prev_pw = self._widgetWidthCache.pop(id(parent_widget), None)
            if prev_pw is not None and prev_pw > removed_max:
                removed_max = prev_pw

        item.widget.deleteLater()
        self.history.remove(routeKey)
        if self._isAutoExpandWidthEnabled:
            if self._autoExpandWidthDirty or parent_widget is not None or removed_max >= self._cachedMaxItemWidth:
                self._autoExpandWidthDirty = True
                self._updateAutoExpandWidth()
        else:
            self._autoExpandWidthDirty = True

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

        track_range = self._isAutoResizeEnabled and self._isAutoDetectContentMinimumWidthEnabled
        old_range = self._lastAutoResizeRange
        if track_range and old_range is None:
            old_range = self.getAutoResizeRange()
        self._isAutoExpandWidthEnabled = False
        self.expandWidth = int(width)
        self._applyItemExpandWidth(self.expandWidth)
        if track_range:
            new_range = self.getAutoResizeRange()
            if self._shouldCollapseOnRangeChange(old_range, new_range):
                self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
                return
            self._syncExpandedWidth(self.expandWidth)
            self._refreshAutoResizeForRangeChange(old_range=old_range, new_range=new_range)
            return
        self._syncExpandedWidth(self.expandWidth)

    def setMinimumExpandWidth(self, width: int):
        """ Set the minimum window width that allows panel to be expanded """
        track_range = self._isAutoResizeEnabled and self._isAutoDetectContentMinimumWidthEnabled
        old_range = self._lastAutoResizeRange
        if track_range and old_range is None:
            old_range = self.getAutoResizeRange()
        self.minimumExpandWidth = width
        if track_range:
            self._refreshAutoResizeForRangeChange(old_range=old_range)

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
        nav_if = self._navigationInterfaceParent()
        if new_mode == NavigationDisplayMode.EXPAND:
            if self.property('menu'):
                self.setProperty('menu', False)
                self.setStyle(QApplication.style())
            if self._parent is not None and not self._parent.isWindow() and self.parent() is not self._parent:
                self._restoreFromMenuToParent(
                    NavigationDisplayMode.EXPAND,
                    target_width=target_width,
                    animating=useAni,
                )
            elif prev_mode == NavigationDisplayMode.MENU and nav_if is not None:
                nav_if.setFixedWidth(target_width)
            elif useAni and self._isManagedByParentLayout():
                self._releaseOwnWidthConstraint()
        else:
            self.setProperty('menu', True)
            self.setStyle(QApplication.style())

            # grab acrylic image
            if self._canDrawAcrylic():
                self.acrylicBrush.grabImage(
                    QRect(self.mapToGlobal(QPoint()), QSize(target_width, self.height())))

            if self._parent is not None and not self._parent.isWindow() and self.parent() is not self.window():
                self._saveMenuOriginState()
                pos = self.mapTo(self.window(), QPoint(0, 0))
                cur_h = self.height()
                if nav_if is None:
                    self._releaseOwnWidthConstraint()
                self.setParent(self.window())
                self.move(pos)
                if cur_h > 0:
                    self.resize(self.width(), cur_h)

            self.show()
            self.raise_()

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
            if new_mode == NavigationDisplayMode.EXPAND and self._isManagedByParentLayout():
                self.setFixedWidth(target_width)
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

        if self._isManagedByParentLayout():
            self._releaseOwnWidthConstraint()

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
        if e.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self._widgetWidthCache.clear()
            self._autoExpandWidthDirty = True
            if self._isAutoExpandWidthEnabled:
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
                range_changed = (
                    self._isAutoDetectContentMinimumWidthEnabled
                    and self.getAutoResizeRange() != self._lastAutoResizeRange
                )
                if w != self._lastAutoResizeWidth or range_changed:
                    self._lastAutoResizeWidth = w
                    self._checkAutoResize(w)
        elif e.type() == QEvent.LayoutRequest:
            if self._isAutoDetectContentMinimumWidthEnabled and self._isAutoResizeEnabled:
                self._scheduleAutoResizeRefresh()
        elif e.type() == QEvent.Resize:
            w = QResizeEvent(e).size().width()
            
            # 优先检查自动伸缩（仅在宽度实际变化时触发）
            if self._isAutoResizeEnabled:
                if w != self._lastAutoResizeWidth:
                    self._lastAutoResizeWidth = w
                    self._checkAutoResize(w)
            elif self._isCollapsible:
                # 统一使用实际展开阈值（尊重 _isCollapsible）
                expand_threshold = self._expandModeThreshold()
                if w < expand_threshold and self.displayMode == NavigationDisplayMode.EXPAND:
                    self.collapse()
                elif (
                    w >= expand_threshold
                    and self.displayMode == NavigationDisplayMode.COMPACT
                    and not self._isMenuButtonVisible
                    and not self.isMinimalEnabled
                ):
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

            self._restoreFromMenuToParent(self.displayMode, target_width=48, animating=False)
            self.displayModeChanged.emit(self.displayMode)
        else:
            target = self.effectiveExpandWidth()
            if self.width() != target:
                self._applyItemExpandWidth(target)
                self.resize(target, self.height())

            if self.displayMode == NavigationDisplayMode.EXPAND:
                if self.property('menu'):
                    self.setProperty('menu', False)
                    self.setStyle(QApplication.style())
                self._restoreFromMenuToParent(
                    NavigationDisplayMode.EXPAND,
                    target_width=self.width(),
                    animating=False,
                )

    def _onExpandValueChanged(self):
        """ update window when animation runs to prevent ghosting in acrylic mode """
        window = self.window()
        if hasattr(window, 'isAcrylicEffectEnabled') and window.isAcrylicEffectEnabled():
            window.update()

    def _setWidgetCompacted(self, isCompacted: bool):
        """ set whether the navigation widget is compacted """
        for item in self.findChildren(NavigationWidget):
            item.setCompacted(isCompacted)

    def _setHostedTopMargin(self, top: int):
        """Adjust the panel's layout top margin for a host window-owned title bar."""
        top = max(0, int(top))
        m = self.vBoxLayout.contentsMargins()
        if m.top() == top:
            return
        self.vBoxLayout.setContentsMargins(m.left(), top, m.right(), m.bottom())
        self.updateGeometry()
        if self._navigationInterfaceParent() is not None:
            self._parent.setMinimumHeight(self.layoutMinHeight())

    def layoutMinHeight(self):
        th = self.topLayout.minimumSize().height()
        bh = self.bottomLayout.minimumSize().height()
        sh = sum(w.height() for w in self.findChildren(NavigationSeparator))
        spacing = self.topLayout.count() * self.topLayout.spacing()
        spacing += self.bottomLayout.count() * self.bottomLayout.spacing()
        top = self.vBoxLayout.contentsMargins().top()
        return top + 4 + th + bh + sh + spacing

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

        # Solid / high-contrast / fallback overlay panel with crisp border and opaque fill;
        # under an active native Mica/Acrylic backdrop keep the popup alpha so the material
        # shows through while still erasing page content/text underneath.
        spec = surface_spec(self, SurfaceRole.POPUP, SurfaceState.NORMAL)
        bg = QColor(spec.background)
        native_translucent = bool(spec.effectsAllowed and bg.alpha() < 255)
        if not native_translucent:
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
        if native_translucent:
            # Source (not SourceOver) replaces the backing-store pixels painted by content
            # behind the raised overlay, preserving the popup alpha for DWM.
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.setPen(Qt.NoPen)
            painter.setBrush(bg)
            painter.drawPath(simplified)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.setPen(QPen(spec.border, bw))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(simplified)
        else:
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

