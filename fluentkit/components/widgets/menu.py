# coding:utf-8
"""RoundMenu and specialized fluent menus.

Implementation modules live under ``_menu/`` (M12.3):
- ``_menu.state``: enums, lifetime helpers, submenu/position/edit-menu/animation gating logic
- ``_menu.delegates``: ``CustomMenuStyle``, ``SubMenuItemWidget``, and menu item delegates
- ``_menu.animation``: ``MenuAnimationManager`` registry and concrete animation managers
"""
from contextlib import contextmanager as _contextmanager
from enum import Enum
from typing import Dict, List, Tuple, Union
import weakref

from framelesskit import WindowEffect
from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    QObject,
    QModelIndex,
    Qt,
    QSize,
    QRectF,
    Signal,
    QPoint,
    QTimer,
    QParallelAnimationGroup,
    QRect,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QIcon,
    QColor,
    QPainter,
    QPen,
    QPixmap,
    QRegion,
    QTextCursor,
    QHoverEvent,
    QFontMetrics,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QGraphicsDropShadowEffect,
    QListWidget,
    QWidget,
    QHBoxLayout,
    QListWidgetItem,
    QLineEdit,
    QTextEdit,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QLabel,
)

from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconEngine, Action, FluentIconBase, Icon
from ...common.style_sheet import FluentStyleSheet, themeColor
from ...common.screen import getCurrentScreenGeometry
from ...common.font import getFont
from ...common.config import isDarkTheme
from ...common.design_tokens import (
    MotionToken,
    SemanticColor as _SemanticColor,
    motionDuration,
    semanticColor as _semanticColor,
    widgetReducedMotion,
)
from .scroll_bar import SmoothScrollDelegate
from .tool_tip import ItemViewToolTipDelegate, ItemViewToolTipType
from .acrylic_label import (
    _is_high_contrast_mode,
    _popup_border_color,
    _popup_effects_allowed,
    _popup_surface_color,
    _qcolor_to_qss_rgba,
    _resolve_host_window,
    _sync_popup_material_property,
)
from ._menu.animation import (
    DropDownMenuAnimationManager,
    DummyMenuAnimationManager,
    FadeInDropDownMenuAnimationManager,
    FadeInPullUpMenuAnimationManager,
    MenuAnimationManager,
    PullUpMenuAnimationManager,
)
from ._menu.delegates import (
    CheckIndicatorMenuItemDelegate,
    CheckableMenuItemDelegate,
    CustomMenuStyle,
    IndicatorMenuItemDelegate,
    MenuItemDelegate,
    RadioIndicatorMenuItemDelegate,
    ShortcutMenuItemDelegate,
    SubMenuItemWidget,
    createCheckableMenuItemDelegate,
)
from ._menu.state import (
    MenuAnimationType,
    MenuIndicatorType,
    _disconnectAllMenuActionConnections,
    _isQtObjectValid,
    resolveEditMenuActionKeys as _resolveEditMenuActionKeys,
    resolveEffectiveAnimationType as _resolveEffectiveAnimationType,
    resolveSubMenuPosition as _resolveSubMenuPosition,
)


class DWMMenu(QMenu):
    """ A menu with DWM shadow """

    def __init__(self, title: str = "", parent: Union[QWidget, None] = None) -> None:
        super().__init__(title, parent)
        self.windowEffect = WindowEffect(self)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Popup | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyle(CustomMenuStyle())
        FluentStyleSheet.MENU.apply(self)

    def event(self, e: QEvent):
        if e.type() == QEvent.WinIdChange:
            try:
                hwnd = int(self.internalWinId())
            except Exception:
                hwnd = 0
            if hwnd > 0:
                self.windowEffect.addMenuShadowEffect(hwnd)
        return QMenu.event(self, e)


class MenuActionListWidget(QListWidget):
    """ Menu action list widget """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._itemHeight = 28
        self._maxVisibleItems = -1  # adjust visible items according to the size of screen
        self._suppressAdjust = False
        self._batchDepth = 0
        self._pendingAdjust = False

        self.setViewportMargins(0, 6, 0, 6)
        self.setTextElideMode(Qt.ElideNone)
        self.setDragEnabled(False)
        self.setMouseTracking(True)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setIconSize(QSize(14, 14))
        self.setItemDelegate(ShortcutMenuItemDelegate(self))

        self.scrollDelegate = SmoothScrollDelegate(self)

        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def _isAdjustSuppressed(self) -> bool:
        return bool(self._suppressAdjust or self._batchDepth > 0)

    def _requestAdjustSize(self):
        if self._batchDepth > 0:
            self._pendingAdjust = True
            return
        if self._suppressAdjust:
            return
        self.adjustSize()

    @_contextmanager
    def _batchUpdates(self, *, adjustOnExit: bool = True):
        """Nestable, exception-safe guard that defers adjustSize until outermost exit."""
        self._batchDepth += 1
        completed = False
        try:
            yield
            completed = True
        finally:
            self._batchDepth -= 1
            if self._batchDepth == 0:
                pending = self._pendingAdjust
                self._pendingAdjust = False
                if (
                    pending
                    and (adjustOnExit or not completed)
                    and not self._suppressAdjust
                    and _isQtObjectValid(self)
                ):
                    self.adjustSize()
                    parent = self.parentWidget()
                    if isinstance(parent, RoundMenu) and parent.view is self:
                        parent.adjustSize()

    def insertItem(self, row, item):
        """ inserts menu item at the position in the list given by row """
        super().insertItem(row, item)
        self._requestAdjustSize()

    def addItem(self, item):
        """ add menu item at the end """
        super().addItem(item)
        self._requestAdjustSize()

    def takeItem(self, row):
        """ delete item from list """
        item = super().takeItem(row)
        self._requestAdjustSize()
        return item

    def adjustSize(self, pos=None, aniType=MenuAnimationType.NONE):
        width = -1
        height = -1
        for i in range(self.count()):
            item = self.item(i)
            if item.isHidden():
                continue
            s = item.sizeHint()
            sw = s.width()
            if sw > width:
                width = sw
            if width < 1:
                width = 1
            height += s.height()
            if height < 1:
                height = 1

        w, h = MenuAnimationManager.make(self, aniType).availableViewSize(pos)

        m = self.viewportMargins()
        margin_h = m.top() + m.bottom() + 3
        width = max(min(w, width + m.left() + m.right() + 2), self.minimumWidth())
        height = min(h, height + margin_h)

        max_visible = self.maxVisibleItems()
        if max_visible > 0:
            height = min(height, max_visible * self._itemHeight + margin_h)

        self.setFixedSize(width, height)
        self._pendingAdjust = False

    def setItemHeight(self, height: int):
        """ set the height of item """
        if height == self._itemHeight:
            return

        for i in range(self.count()):
            item = self.item(i)
            if not self.itemWidget(item):
                item.setSizeHint(QSize(item.sizeHint().width(), height))

        self._itemHeight = height
        self._requestAdjustSize()

    def setMaxVisibleItems(self, num: int):
        """ set the maximum visible items """
        self._maxVisibleItems = num
        self._requestAdjustSize()

    def maxVisibleItems(self):
        return self._maxVisibleItems

    def heightForAnimation(self, pos: QPoint, aniType: MenuAnimationType):
        """ height for animation """
        ih = self.itemsHeight()
        _, sh = MenuAnimationManager.make(self, aniType).availableViewSize(pos)
        return min(ih, sh)

    def itemsHeight(self):
        """ Return the height of all items """
        visibleItems = [self.item(i) for i in range(self.count()) if not self.item(i).isHidden()]
        N = len(visibleItems) if self.maxVisibleItems() < 0 else min(self.maxVisibleItems(), len(visibleItems))
        h = sum(visibleItems[i].sizeHint().height() for i in range(N))
        m = self.viewportMargins()
        return h + m.top() + m.bottom()


class RoundMenu(QMenu):
    """ Round corner menu """

    closedSignal = Signal()

    def __init__(self, title: str = "", parent: Union[QWidget, None] = None) -> None:
        super().__init__(parent=parent)
        self.setTitle(title)
        self._icon = QIcon()
        self._actions = []  # type: List[QAction]
        self._actionItems = {}
        self._actionConnections = {}
        self._subMenus = []
        self._batchDepth = 0
        self._layoutCache = None
        self._batchEmptyIcon = None
        self._batchIsShortcutDelegate = None
        self._batchNeedsFullRefresh = False
        self._lastHasIcon = False
        self._lastMaxShortcutWidth = 0

        self.isSubMenu = False
        self.parentMenu = None
        self.menuItem = None
        self.lastHoverItem = None
        self.lastHoverSubMenuItem = None
        self.isHideBySystem = True
        self.itemHeight = 28

        self.hBoxLayout = QHBoxLayout(self)
        self.view = MenuActionListWidget(self)

        self.aniManager = None
        self.timer = QTimer(self)

        connections = self._actionConnections

        def _cleanup_menu_actions():
            _disconnectAllMenuActionConnections(connections)

        self.destroyed[()].connect(_cleanup_menu_actions)

        self.__initWidgets()

    def __initWidgets(self):
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint |
                            Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)

        # QWidget.setStyle does not take ownership. Keep the style alive across
        # Python collection and Qt's deferred deletion of popup menus.
        style = QStyleFactory.create("fusion")
        style.setParent(self)
        self.setStyle(style)

        self.timer.setSingleShot(True)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self._onShowMenuTimeOut)

        self.setShadowEffect()
        self.hBoxLayout.addWidget(self.view, 1, Qt.AlignCenter)

        self.hBoxLayout.setContentsMargins(12, 8, 12, 20)
        FluentStyleSheet.MENU.apply(self)
        self._syncPopupSurface()

        self.view.itemClicked.connect(self._onItemClicked)
        self.view.itemEntered.connect(self._onItemEntered)

    def _syncPopupSurface(self):
        host = _resolve_host_window(self)
        _sync_popup_material_property(self, host=host)
        bg = _popup_surface_color(self, "popup", host=host)
        bg.setAlpha(255)
        border = _popup_border_color(self, host=host)
        self._popupSurfaceColor = bg
        self._popupEffectsAllowed = _popup_effects_allowed(self, host=host)
        hc = _is_high_contrast_mode(self, host=host)

        if _isQtObjectValid(self.view) and not bool(self.view.property("transparent")):
            bw = 2 if hc else 1
            self.view.setStyleSheet(
                f"MenuActionListWidget {{ background-color: {_qcolor_to_qss_rgba(bg)}; "
                f"border: {bw}px solid {_qcolor_to_qss_rgba(border)}; }}"
            )

        shadow = getattr(self, "shadowEffect", None)
        if _isQtObjectValid(shadow):
            shadow.setEnabled(not hc)

    def setMaxVisibleItems(self, num: int):
        """ set the maximum visible items """
        self.view.setMaxVisibleItems(num)
        self.adjustSize()

    def setItemHeight(self, height):
        """ set the height of menu item """
        if height == self.itemHeight:
            return

        self.itemHeight = height
        self.view.setItemHeight(height)

    def _defaultShadowColor(self) -> QColor:
        """Derive a subtle menu shadow color from SemanticColor.BG_MASK."""
        base = QColor(_semanticColor(_SemanticColor.BG_MASK, widget=self))
        base.setAlpha(max(0, min(255, round(base.alpha() * 30 / 77))))
        return base

    def setShadowEffect(self, blurRadius=30, offset=(0, 8), color=None):
        """ add shadow to dialog """
        self.shadowEffect = QGraphicsDropShadowEffect(self.view)
        self.shadowEffect.setBlurRadius(blurRadius)
        self.shadowEffect.setOffset(*offset)
        shadowColor = self._defaultShadowColor() if color is None else QColor(color)
        self.shadowEffect.setColor(shadowColor)
        self.view.setGraphicsEffect(None)
        self.view.setGraphicsEffect(self.shadowEffect)

    def _setParentMenu(self, parent, item):
        self.parentMenu = parent
        self.menuItem = item
        self.isSubMenu = True if parent else False

    def adjustSize(self):
        m = self.layout().contentsMargins()
        w = self.view.width() + m.left() + m.right()
        h = self.view.height() + m.top() + m.bottom()
        self.setFixedSize(w, h)

    def icon(self):
        return self._icon

    def title(self):
        return self._title

    def clear(self):
        """ clear all actions, submenus, and separators """
        self._batchDepth += 1
        try:
            with self.view._batchUpdates(adjustOnExit=False):
                while self._actions:
                    self.removeAction(self._actions[-1])

                while self._subMenus:
                    self.removeMenu(self._subMenus[-1])

                while self.view.count() > 0:
                    item = self.view.item(0)
                    self._removeItem(item)
        finally:
            self._batchDepth -= 1

        self._lastHasIcon = False
        self._lastMaxShortcutWidth = 0
        if self._batchDepth == 0 and _isQtObjectValid(self.view):
            if self.view._isAdjustSuppressed():
                self.view._requestAdjustSize()
            else:
                self.view.adjustSize()
                self.adjustSize()

    def setIcon(self, icon: Union[QIcon, FluentIconBase]):
        """ set the icon of menu """
        if isinstance(icon, FluentIconBase):
            icon = Icon(icon)

        self._icon = icon

    def setTitle(self, title: str):
        self._title = title
        super().setTitle(title)

    def addWidget(self, widget: QWidget, selectable=True, onClick=None):
        """ add custom widget """
        action = QAction()
        action.setProperty('selectable', selectable)

        item = self._createActionItem(action)
        item.setSizeHint(widget.size())

        self.view.addItem(item)
        self.view.setItemWidget(item, widget)

        if not selectable:
            item.setFlags(Qt.NoItemFlags)

        if onClick:
            action.triggered.connect(onClick)

        self.adjustSize()

    def _itemForAction(self, action: QAction):
        """ Return the QListWidgetItem owned by this menu for `action`. """
        if action is None:
            return None
        return self._actionItems.get(id(action))

    def _hasAction(self, action: QAction) -> bool:
        return action is not None and id(action) in self._actionItems

    def _disconnectActionSignals(self, action: QAction):
        action_id = id(action)
        entry = self._actionConnections.pop(action_id, None)
        if not entry:
            return
        act_ref, changed_slot, destroyed_slot = entry
        act = act_ref()
        if act is None or not _isQtObjectValid(act):
            return
        for sig, slot in ((act.changed, changed_slot), (act.destroyed, destroyed_slot)):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _onActionDestroyed(self, action_id: int):
        if not _isQtObjectValid(self):
            return
        self._actionConnections.pop(action_id, None)
        item = self._actionItems.pop(action_id, None)
        self._actions = [a for a in self._actions if id(a) != action_id]
        if item is not None:
            self._removeItem(item)
            if _isQtObjectValid(self.view):
                self._refreshAllItemsLayout()
            self.adjustSize()

    def _createActionItem(self, action: QAction, before=None):
        """ create menu action item  """
        if not before:
            self._actions.append(action)
            super().addAction(action)
        elif before in self._actions:
            index = self._actions.index(before)
            self._actions.insert(index, action)
            super().insertAction(before, action)
        else:
            raise ValueError('`before` is not in the action list')

        item = QListWidgetItem(self._createItemIcon(action), action.text())
        self._adjustItemText(item, action)

        if action.isEnabled():
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        else:
            item.setFlags(Qt.NoItemFlags)
        self._syncItemToolTip(item, action)

        action_id = id(action)
        item.setData(Qt.UserRole, action)
        self._actionItems[action_id] = item

        menu_ref = weakref.ref(self)
        act_ref = weakref.ref(action)

        def _changed_slot():
            menu = menu_ref()
            act = act_ref()
            if menu is not None and _isQtObjectValid(menu) and act is not None and _isQtObjectValid(act):
                menu._onActionChanged(act)

        def _destroyed_slot():
            menu = menu_ref()
            if menu is not None and _isQtObjectValid(menu):
                menu._onActionDestroyed(action_id)

        action.changed.connect(_changed_slot)
        action.destroyed[()].connect(_destroyed_slot)
        self._actionConnections[action_id] = (act_ref, _changed_slot, _destroyed_slot)
        return item

    def _syncItemToolTip(self, item: QListWidgetItem, action: QAction):
        tip = action.toolTip()
        if tip and tip != action.text():
            item.setToolTip(tip)
        else:
            item.setToolTip("")

    def _hasItemIcon(self):
        if self._layoutCache is not None:
            return self._layoutCache[0]
        return any(
            _isQtObjectValid(i) and not i.icon().isNull()
            for i in self._actions + self._subMenus
        )

    def _hasSubMenuIcon(self) -> bool:
        return any(
            _isQtObjectValid(sm) and not sm.icon().isNull()
            for sm in self._subMenus
        )

    def _adjustItemText(self, item: QListWidgetItem, action: QAction):
        """ adjust the text of item """
        if self._layoutCache is not None:
            hasIcon, sw, fm = self._layoutCache
            if sw:
                is_sc = self._batchIsShortcutDelegate
                if is_sc is None:
                    is_sc = isinstance(self.view.itemDelegate(), ShortcutMenuItemDelegate)
                raw_sw = sw + 22 if is_sc else 0
            else:
                raw_sw = 0
        else:
            hasIcon = self._hasItemIcon()
            if isinstance(self.view.itemDelegate(), ShortcutMenuItemDelegate):
                raw_sw = self._longestShortcutWidth()
                if raw_sw:
                    raw_sw += 22
            else:
                raw_sw = 0
            fm = self.view.fontMetrics()

        text = action.text()
        if not hasIcon:
            item.setText(text)
            w = 40 + fm.boundingRect(text).width() + raw_sw
        else:
            display_text = " " + text
            item.setText(display_text)
            space = 4 - fm.boundingRect(" ").width()
            w = 60 + fm.boundingRect(display_text).width() + raw_sw + space

        item.setSizeHint(QSize(w, self.itemHeight))
        return w

    def _longestShortcutWidth(self):
        """ longest shortcut key """
        if self._layoutCache is not None:
            return self._layoutCache[1]
        fm = QFontMetrics(getFont(12))
        return max(
            (
                fm.horizontalAdvance(a.shortcut().toString(QKeySequence.NativeText))
                for a in self.menuActions()
                if _isQtObjectValid(a) and a.isVisible() and not a.shortcut().isEmpty()
            ),
            default=0,
        )

    def _createItemIcon(self, w):
        """ create the icon of menu item """
        if not _isQtObjectValid(w):
            return QIcon()

        hasIcon = self._hasItemIcon()
        if not hasIcon:
            return QIcon()

        icon = w.icon()
        if icon.isNull():
            if self._layoutCache is not None and self._batchEmptyIcon is not None:
                return self._batchEmptyIcon
            pixmap = QPixmap(self.view.iconSize())
            pixmap.fill(Qt.transparent)
            empty = QIcon(pixmap)
            if self._layoutCache is not None:
                self._batchEmptyIcon = empty
            return empty

        return QIcon(FluentIconEngine(icon))

    def _computeLayoutCache(self):
        hasIcon = any(
            _isQtObjectValid(i) and not i.icon().isNull()
            for i in self._actions + self._subMenus
        )
        shortcut_fm = QFontMetrics(getFont(12))
        maxSw = max(
            (
                shortcut_fm.horizontalAdvance(a.shortcut().toString(QKeySequence.NativeText))
                for a in self.menuActions()
                if _isQtObjectValid(a) and a.isVisible() and not a.shortcut().isEmpty()
            ),
            default=0,
        )
        return (hasIcon, maxSw, self.view.fontMetrics())

    def _refreshActionItems(self, actions):
        for act in actions:
            if not _isQtObjectValid(act):
                continue
            item = self._itemForAction(act)
            if item is not None and not self.view.itemWidget(item):
                item.setIcon(self._createItemIcon(act))
                self._adjustItemText(item, act)

    def _refreshAllItemsLayout(self):
        cache = self._computeLayoutCache()
        prev_cache = self._layoutCache
        prev_empty_icon = self._batchEmptyIcon
        prev_is_sc = self._batchIsShortcutDelegate
        self._layoutCache = cache
        self._batchEmptyIcon = None
        self._batchIsShortcutDelegate = isinstance(self.view.itemDelegate(), ShortcutMenuItemDelegate)
        try:
            self._refreshActionItems(list(self._actions))
        finally:
            self._layoutCache = prev_cache
            self._batchEmptyIcon = prev_empty_icon
            self._batchIsShortcutDelegate = prev_is_sc
        self._lastHasIcon = cache[0]
        self._lastMaxShortcutWidth = cache[1]
        self.view._requestAdjustSize()

    def _applyItemVisibility(self, item: QListWidgetItem, action: QAction):
        item.setHidden(not action.isVisible())

    def addAction(self, action: Union[QAction, Action]):
        """ add action to menu """
        if not _isQtObjectValid(action) or self._hasAction(action):
            return

        if self._batchDepth > 0:
            item = self._createActionItem(action)
            self.view.addItem(item)
            self._applyItemVisibility(item, action)
            return

        prev_has_icon = self._lastHasIcon
        prev_max_sw = self._lastMaxShortcutWidth
        item = self._createActionItem(action)
        self.view.addItem(item)
        self._applyItemVisibility(item, action)

        new_has_icon = prev_has_icon or not action.icon().isNull()
        new_max_sw = prev_max_sw
        if action.isVisible() and not action.shortcut().isEmpty():
            sc_w = QFontMetrics(getFont(12)).horizontalAdvance(
                action.shortcut().toString(QKeySequence.NativeText)
            )
            new_max_sw = max(prev_max_sw, sc_w)

        if new_has_icon != prev_has_icon or new_max_sw != prev_max_sw:
            self._refreshAllItemsLayout()
        else:
            self._layoutCache = (new_has_icon, new_max_sw, self.view.fontMetrics())
            try:
                item.setIcon(self._createItemIcon(action))
                self._adjustItemText(item, action)
            finally:
                self._layoutCache = None
            self.view.adjustSize()
        self.adjustSize()

    def insertAction(self, before: Union[QAction, Action], action: Union[QAction, Action]):
        """ inserts action to menu, before the action before """
        if not self._hasAction(before) or not _isQtObjectValid(action) or self._hasAction(action):
            return

        beforeItem = self._itemForAction(before)
        if not beforeItem:
            return

        index = self.view.row(beforeItem)
        if self._batchDepth > 0:
            item = self._createActionItem(action, before)
            self.view.insertItem(index, item)
            self._applyItemVisibility(item, action)
            return

        prev_has_icon = self._lastHasIcon
        prev_max_sw = self._lastMaxShortcutWidth
        item = self._createActionItem(action, before)
        self.view.insertItem(index, item)
        self._applyItemVisibility(item, action)

        new_has_icon = prev_has_icon or not action.icon().isNull()
        new_max_sw = prev_max_sw
        if action.isVisible() and not action.shortcut().isEmpty():
            sc_w = QFontMetrics(getFont(12)).horizontalAdvance(
                action.shortcut().toString(QKeySequence.NativeText)
            )
            new_max_sw = max(prev_max_sw, sc_w)

        if new_has_icon != prev_has_icon or new_max_sw != prev_max_sw:
            self._refreshAllItemsLayout()
        else:
            self._layoutCache = (new_has_icon, new_max_sw, self.view.fontMetrics())
            try:
                item.setIcon(self._createItemIcon(action))
                self._adjustItemText(item, action)
            finally:
                self._layoutCache = None
            self.view.adjustSize()
        self.adjustSize()

    def _batchAddOrInsert(self, actions: List[Union[QAction, Action]], before=None):
        is_insert = before is not None
        if is_insert and (not self._hasAction(before) or not self._itemForAction(before)):
            return

        actions_list = list(actions)
        if not actions_list:
            return

        is_outermost = self._batchDepth == 0
        prev_cache = self._layoutCache
        prev_empty_icon = self._batchEmptyIcon
        prev_is_sc = self._batchIsShortcutDelegate
        prev_has_icon = self._lastHasIcon
        prev_max_sw = self._lastMaxShortcutWidth
        prev_actions = list(self._actions) if (is_outermost and self._actions) else None
        initial_count = len(self._actionItems)

        new_has_icon = (
            prev_has_icon
            or (prev_cache[0] if prev_cache is not None else False)
            or self._hasSubMenuIcon()
        )
        new_max_sw = max(prev_max_sw, prev_cache[1] if prev_cache is not None else 0)
        seen_ids = set(self._actionItems.keys())
        shortcut_fm = None
        for act in actions_list:
            if not _isQtObjectValid(act):
                continue
            act_id = id(act)
            if act_id in seen_ids:
                continue
            seen_ids.add(act_id)
            if not new_has_icon and not act.icon().isNull():
                new_has_icon = True
            if act.isVisible() and not act.shortcut().isEmpty():
                if shortcut_fm is None:
                    shortcut_fm = QFontMetrics(getFont(12))
                sc_w = shortcut_fm.horizontalAdvance(
                    act.shortcut().toString(QKeySequence.NativeText)
                )
                if sc_w > new_max_sw:
                    new_max_sw = sc_w

        view_valid = _isQtObjectValid(self.view)
        fm = self.view.fontMetrics() if view_valid else None
        is_sc = (
            isinstance(self.view.itemDelegate(), ShortcutMenuItemDelegate)
            if view_valid
            else False
        )

        self._batchDepth += 1
        self._layoutCache = (new_has_icon, new_max_sw, fm) if fm is not None else None
        self._batchEmptyIcon = None
        self._batchIsShortcutDelegate = is_sc
        completed = False
        should_adjust = False
        try:
            with self.view._batchUpdates(adjustOnExit=False):
                try:
                    if is_insert:
                        for action in actions_list:
                            self.insertAction(before, action)
                    else:
                        for action in actions_list:
                            self.addAction(action)
                    completed = True
                finally:
                    if not _isQtObjectValid(self.view):
                        pass
                    elif not completed:
                        if is_outermost:
                            actual_cache = self._computeLayoutCache()
                            if actual_cache[0] != new_has_icon or actual_cache[1] != new_max_sw:
                                self._refreshAllItemsLayout()
                            else:
                                self._lastHasIcon = actual_cache[0]
                                self._lastMaxShortcutWidth = actual_cache[1]
                                if len(self._actionItems) != initial_count:
                                    self.view._requestAdjustSize()
                        else:
                            self._batchNeedsFullRefresh = True
                    else:
                        added_any = len(self._actionItems) != initial_count
                        if is_outermost:
                            if self._batchNeedsFullRefresh:
                                self._batchNeedsFullRefresh = False
                                self._refreshAllItemsLayout()
                                should_adjust = True
                            else:
                                metrics_changed = (
                                    new_has_icon != prev_has_icon
                                    or new_max_sw != prev_max_sw
                                )
                                self._lastHasIcon = new_has_icon
                                self._lastMaxShortcutWidth = new_max_sw
                                if added_any and prev_actions and metrics_changed:
                                    self._layoutCache = (new_has_icon, new_max_sw, fm)
                                    self._batchIsShortcutDelegate = is_sc
                                    self._refreshActionItems(prev_actions)
                                if added_any:
                                    should_adjust = True
                                    self.view._requestAdjustSize()
                        elif prev_cache is not None and (
                            new_has_icon != prev_cache[0] or new_max_sw != prev_cache[1]
                        ):
                            self._batchNeedsFullRefresh = True
        finally:
            self._batchDepth -= 1
            self._layoutCache = prev_cache
            self._batchEmptyIcon = prev_empty_icon
            self._batchIsShortcutDelegate = prev_is_sc
            if self._batchDepth == 0:
                self._batchNeedsFullRefresh = False

        if (
            completed
            and is_outermost
            and should_adjust
            and _isQtObjectValid(self.view)
            and not self.view._isAdjustSuppressed()
        ):
            self.view.adjustSize()
            self.adjustSize()

    def addActions(self, actions: List[Union[QAction, Action]]):
        """ add actions to menu """
        self._batchAddOrInsert(actions)

    def insertActions(self, before: Union[QAction, Action], actions: List[Union[QAction, Action]]):
        """ inserts the actions actions to menu, before the action before """
        self._batchAddOrInsert(actions, before=before)

    def removeAction(self, action: Union[QAction, Action]):
        """ remove action from menu """
        if not self._hasAction(action):
            return

        self._disconnectActionSignals(action)
        item = self._actionItems.pop(id(action), None)
        self._actions = [a for a in self._actions if id(a) != id(action)]

        if item is not None:
            self._removeItem(item)

        if _isQtObjectValid(action):
            super().removeAction(action)

        if _isQtObjectValid(self.view) and self._batchDepth == 0:
            prev_has_icon = self._lastHasIcon
            prev_max_sw = self._lastMaxShortcutWidth
            cache = self._computeLayoutCache()
            if cache[0] != prev_has_icon or cache[1] != prev_max_sw:
                self._refreshAllItemsLayout()
            else:
                self.view.adjustSize()
            self.adjustSize()

    def removeMenu(self, menu):
        """ remove submenu """
        if menu not in self._subMenus:
            return

        item = menu.menuItem
        self._subMenus.remove(menu)
        self._removeItem(item)

    def setDefaultAction(self, action: Union[QAction, Action]):
        """ set the default action """
        if not self._hasAction(action):
            return

        item = self._itemForAction(action)
        if item:
            self.view.setCurrentItem(item)

    def addMenu(self, menu):
        """ add sub menu """
        if not isinstance(menu, RoundMenu):
            raise ValueError('`menu` should be an instance of `RoundMenu`.')

        item, w = self._createSubMenuItem(menu)
        self.view.addItem(item)
        self.view.setItemWidget(item, w)
        self.adjustSize()

    def insertMenu(self, before: Union[QAction, Action], menu):
        """ insert menu before action `before` """
        if not isinstance(menu, RoundMenu):
            raise ValueError('`menu` should be an instance of `RoundMenu`.')

        if before not in self._actions:
            raise ValueError('`before` should be in menu action list')

        beforeItem = self._itemForAction(before)
        if beforeItem is None:
            raise ValueError('`before` item is missing from menu')

        item, w = self._createSubMenuItem(menu)
        self.view.insertItem(self.view.row(beforeItem), item)
        self.view.setItemWidget(item, w)
        self.adjustSize()

    def _createSubMenuItem(self, menu):
        self._subMenus.append(menu)

        item = QListWidgetItem(self._createItemIcon(menu), menu.title())
        if not self._hasItemIcon():
            w = 60 + self.view.fontMetrics().boundingRect(menu.title()).width()
        else:
            item.setText(" " + item.text())
            w = 72 + self.view.fontMetrics().boundingRect(item.text()).width()

        menu._setParentMenu(self, item)
        item.setSizeHint(QSize(w, self.itemHeight))
        item.setData(Qt.UserRole, menu)
        w = SubMenuItemWidget(menu, item, self)
        w.showMenuSig.connect(self._showSubMenu)
        w.resize(item.sizeHint())

        return item, w

    def _removeItem(self, item):
        self.view.takeItem(self.view.row(item))
        item.setData(Qt.UserRole, None)

        widget = self.view.itemWidget(item)
        if widget:
            widget.deleteLater()

    def _showSubMenu(self, item):
        """ show sub menu """
        self.lastHoverItem = item
        self.lastHoverSubMenuItem = item
        self.timer.stop()
        self.timer.start()

    def _onShowMenuTimeOut(self):
        if self.lastHoverSubMenuItem is None or self.lastHoverItem is not self.lastHoverSubMenuItem:
            return

        w = self.view.itemWidget(self.lastHoverSubMenuItem)

        if w.menu.parentMenu.isHidden():
            return

        itemRect = QRect(w.mapToGlobal(w.rect().topLeft()), w.size())
        pos = _resolveSubMenuPosition(itemRect, w.menu.sizeHint(), getCurrentScreenGeometry())
        w.menu.exec(pos)

    def addSeparator(self):
        """ add seperator to menu """
        m = self.view.viewportMargins()
        w = self.view.width()-m.left()-m.right()

        item = QListWidgetItem()
        item.setFlags(Qt.NoItemFlags)
        item.setSizeHint(QSize(w, 9))
        self.view.addItem(item)
        item.setData(Qt.DecorationRole, "seperator")
        self.adjustSize()

    def _onItemClicked(self, item):
        action = item.data(Qt.UserRole)
        if (
            not _isQtObjectValid(action)
            or not self._hasAction(action)
            or not action.isEnabled()
            or not action.isVisible()
        ):
            return

        if self.view.itemWidget(item) and not action.property('selectable'):
            return

        self._hideMenu(False)

        if not self.isSubMenu:
            action.trigger()
            return

        self._closeParentMenu()
        action.trigger()

    def _closeParentMenu(self):
        menu = self
        while menu:
            menu.close()
            menu = menu.parentMenu

    def _onItemEntered(self, item):
        self.lastHoverItem = item
        if not isinstance(item.data(Qt.UserRole), RoundMenu):
            return

        self._showSubMenu(item)

    def _hideMenu(self, isHideBySystem=False):
        self.isHideBySystem = isHideBySystem
        self.view.clearSelection()
        if self.isSubMenu:
            self.hide()
        else:
            self.close()

    def hideEvent(self, e):
        if self.isHideBySystem and self.isSubMenu:
            self._closeParentMenu()

        self.isHideBySystem = True
        e.accept()

    def closeEvent(self, e):
        e.accept()
        self.closedSignal.emit()
        self.view.clearSelection()

    def menuActions(self):
        return self._actions

    def mousePressEvent(self, e):
        w = self.childAt(e.pos())
        if (w is not self.view) and (not self.view.isAncestorOf(w)):
            self._hideMenu(True)

    def mouseMoveEvent(self, e):
        if not self.isSubMenu:
            return

        pos = e.globalPos()
        view = self.parentMenu.view

        margin = view.viewportMargins()
        rect = view.visualItemRect(self.menuItem).translated(view.mapToGlobal(QPoint()))
        rect = rect.translated(margin.left(), margin.top()+2)
        if self.parentMenu.geometry().contains(pos) and not rect.contains(pos) and \
                not self.geometry().contains(pos):
            view.clearSelection()
            self._hideMenu(False)

    def _onActionChanged(self, action: QAction = None):
        """ action changed slot """
        if not _isQtObjectValid(self):
            return
        if action is None:
            action = self.sender()
        if not isinstance(action, QAction) or not _isQtObjectValid(action):
            return
        item = self._itemForAction(action)
        if item is None or not _isQtObjectValid(self.view):
            return

        old_hidden = item.isHidden()
        new_hidden = not action.isVisible()
        self._syncItemToolTip(item, action)
        item.setHidden(new_hidden)

        if action.isEnabled():
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        else:
            item.setFlags(Qt.NoItemFlags)

        if self._batchDepth > 0:
            return

        prev_has_icon = self._lastHasIcon
        prev_max_sw = self._lastMaxShortcutWidth
        cache = self._computeLayoutCache()
        new_has_icon, new_max_sw, fm = cache

        if new_has_icon != prev_has_icon or new_max_sw != prev_max_sw:
            self._refreshAllItemsLayout()
            self.adjustSize()
        else:
            old_size = item.sizeHint()
            self._layoutCache = cache
            try:
                item.setIcon(self._createItemIcon(action))
                self._adjustItemText(item, action)
            finally:
                self._layoutCache = None
            if old_hidden != new_hidden or item.sizeHint() != old_size:
                self.view.adjustSize()
                self.adjustSize()
        self.view.viewport().update()

    def showEvent(self, e):
        self._syncPopupSurface()
        super().showEvent(e)

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        """ show menu """
        self._syncPopupSurface()
        aniType = _resolveEffectiveAnimationType(
            aniType,
            ani=ani,
            reducedMotion=widgetReducedMotion(self),
            durationMs=motionDuration(MotionToken.MENU, widget=self),
        )

        self.aniManager = MenuAnimationManager.make(self, aniType)
        self.aniManager.exec(pos)

        self.show()

        if self.isSubMenu:
            self.menuItem.setSelected(True)

    def exec_(self, pos: QPoint, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        """ show menu """
        self.exec(pos, ani, aniType)

    def adjustPosition(self):
        m = self.layout().contentsMargins()
        rect = getCurrentScreenGeometry()
        w, h = self.layout().sizeHint().width() + 5, self.layout().sizeHint().height()

        x = min(self.x() - m.left(), rect.right() - w)
        y = self.y()
        if y > rect.bottom() - h:
            y = self.y() - h + m.bottom()

        self.move(x, y)

    def paintEvent(self, e):
        pass


class EditMenu(RoundMenu):
    """ Edit menu """

    def createActions(self):
        self.cutAct = QAction(
            FIF.CUT.icon(),
            self.tr("Cut"),
            self,
            shortcut="Ctrl+X",
            triggered=self.parent().cut,
        )
        self.copyAct = QAction(
            FIF.COPY.icon(),
            self.tr("Copy"),
            self,
            shortcut="Ctrl+C",
            triggered=self.parent().copy,
        )
        self.pasteAct = QAction(
            FIF.PASTE.icon(),
            self.tr("Paste"),
            self,
            shortcut="Ctrl+V",
            triggered=self.parent().paste,
        )
        self.cancelAct = QAction(
            FIF.CANCEL.icon(),
            self.tr("Cancel"),
            self,
            shortcut="Ctrl+Z",
            triggered=self.parent().undo,
        )
        self.selectAllAct = QAction(
            self.tr("Select all"),
            self,
            shortcut="Ctrl+A",
            triggered=self.parent().selectAll
        )
        self.action_list = [
            self.cutAct, self.copyAct,
            self.pasteAct, self.cancelAct, self.selectAllAct
        ]

    def _parentText(self):
        raise NotImplementedError

    def _parentSelectedText(self):
        raise NotImplementedError

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        self.clear()
        self.createActions()

        action_map = {
            "cut": self.cutAct,
            "copy": self.copyAct,
            "paste": self.pasteAct,
            "cancel": self.cancelAct,
            "selectAll": self.selectAllAct,
        }
        keys = _resolveEditMenuActionKeys(
            hasClipboardText=QApplication.clipboard().mimeData().hasText(),
            hasText=bool(self._parentText()),
            hasSelection=bool(self._parentSelectedText()),
            isReadOnly=bool(self.parent().isReadOnly()),
        )
        if not keys:
            return
        self.addActions([action_map[k] for k in keys])

        super().exec(pos, ani, aniType)


class LineEditMenu(EditMenu):
    """ Line edit menu """

    def __init__(self, parent: QLineEdit):
        super().__init__("", parent)
        self.selectionStart = parent.selectionStart()
        self.selectionLength = parent.selectionLength()

    def _onItemClicked(self, item):
        if self.selectionStart >= 0:
            self.parent().setSelection(self.selectionStart, self.selectionLength)

        super()._onItemClicked(item)

    def _parentText(self):
        return self.parent().text()

    def _parentSelectedText(self):
        return self.parent().selectedText()

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        return super().exec(pos, ani, aniType)


class TextEditMenu(EditMenu):
    """ Text edit menu """

    def __init__(self, parent: QTextEdit):
        super().__init__("", parent)
        cursor = parent.textCursor()
        self.selectionStart = cursor.selectionStart()
        self.selectionLength = cursor.selectionEnd() - self.selectionStart + 1

    def _parentText(self):
        return self.parent().toPlainText()

    def _parentSelectedText(self):
        return self.parent().textCursor().selectedText()

    def _onItemClicked(self, item):
        if self.selectionStart >= 0:
            cursor = self.parent().textCursor()
            cursor.setPosition(self.selectionStart)
            cursor.movePosition(
                QTextCursor.Right, QTextCursor.KeepAnchor, self.selectionLength)

        super()._onItemClicked(item)

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        return super().exec(pos, ani, aniType)


class CheckableMenu(RoundMenu):
    """ Checkable menu """

    def __init__(self, title: str = "", parent: Union[QWidget, None] = None, indicatorType: MenuIndicatorType = MenuIndicatorType.CHECK) -> None:
        super().__init__(title, parent)
        self.indicatorType = indicatorType
        self.view.setItemDelegate(createCheckableMenuItemDelegate(indicatorType))
        self.view.setObjectName('checkableListWidget')

        self.actionGroup = None
        if indicatorType == MenuIndicatorType.RADIO:
            self.actionGroup = QActionGroup(self)
            self.actionGroup.setExclusive(True)

    def addAction(self, action: Union[QAction, Action]):
        """ add action to menu """
        if self.actionGroup and _isQtObjectValid(action) and action.isCheckable() and not self._hasAction(action):
            if action.actionGroup() is None:
                self.actionGroup.addAction(action)

        super().addAction(action)

    def _adjustItemText(self, item: QListWidgetItem, action: QAction):
        w = super()._adjustItemText(item, action)
        item.setSizeHint(QSize(w + 26, self.itemHeight))

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        return super().exec(pos, ani, aniType)


class SystemTrayMenu(RoundMenu):
    """ System tray menu """

    def sizeHint(self) -> QSize:
        m = self.layout().contentsMargins()
        s = self.layout().sizeHint()
        return QSize(s.width() - m.right() + 5, s.height() - m.bottom())


class CheckableSystemTrayMenu(CheckableMenu):
    """ Checkable system tray menu """

    def sizeHint(self) -> QSize:
        m = self.layout().contentsMargins()
        s = self.layout().sizeHint()
        return QSize(s.width() - m.right() + 5, s.height() - m.bottom())


class LabelContextMenu(RoundMenu):
    """ Label context menu """

    def __init__(self, parent: QLabel):
        super().__init__("", parent)
        self.selectedText = parent.selectedText()

        self.copyAct = QAction(
            FIF.COPY.icon(),
            self.tr("Copy"),
            self,
            shortcut="Ctrl+C",
            triggered=self._onCopy
        )
        self.selectAllAct = QAction(
            self.tr("Select all"),
            self,
            shortcut="Ctrl+A",
            triggered=self._onSelectAll
        )

    def _onCopy(self):
        QApplication.clipboard().setText(self.selectedText)

    def _onSelectAll(self):
        self.label().setSelection(0, len(self.label().text()))

    def label(self) -> QLabel:
        return self.parent()

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        if self.label().hasSelectedText():
            self.addActions([self.copyAct, self.selectAllAct])
        else:
            self.addAction(self.selectAllAct)

        return super().exec(pos, ani, aniType)


__all__ = [
    # Historical public classes/enums/helpers
    "CustomMenuStyle",
    "DWMMenu",
    "MenuAnimationType",
    "SubMenuItemWidget",
    "MenuItemDelegate",
    "ShortcutMenuItemDelegate",
    "MenuActionListWidget",
    "RoundMenu",
    "MenuAnimationManager",
    "DummyMenuAnimationManager",
    "DropDownMenuAnimationManager",
    "PullUpMenuAnimationManager",
    "FadeInDropDownMenuAnimationManager",
    "FadeInPullUpMenuAnimationManager",
    "EditMenu",
    "LineEditMenu",
    "TextEditMenu",
    "IndicatorMenuItemDelegate",
    "CheckableMenuItemDelegate",
    "RadioIndicatorMenuItemDelegate",
    "CheckIndicatorMenuItemDelegate",
    "MenuIndicatorType",
    "createCheckableMenuItemDelegate",
    "CheckableMenu",
    "SystemTrayMenu",
    "CheckableSystemTrayMenu",
    "LabelContextMenu",
    # Historical baseline re-exports (32106e2 wildcard compatibility)
    "Action",
    "Dict",
    "Enum",
    "FIF",
    "FluentIconBase",
    "FluentIconEngine",
    "FluentStyleSheet",
    "Icon",
    "ItemViewToolTipDelegate",
    "ItemViewToolTipType",
    "List",
    "MotionToken",
    "QAction",
    "QActionGroup",
    "QApplication",
    "QColor",
    "QEasingCurve",
    "QEvent",
    "QFontMetrics",
    "QGraphicsDropShadowEffect",
    "QHBoxLayout",
    "QHoverEvent",
    "QIcon",
    "QKeySequence",
    "QLabel",
    "QLineEdit",
    "QListWidget",
    "QListWidgetItem",
    "QMenu",
    "QModelIndex",
    "QObject",
    "QPainter",
    "QParallelAnimationGroup",
    "QPen",
    "QPixmap",
    "QPoint",
    "QPropertyAnimation",
    "QProxyStyle",
    "QRect",
    "QRectF",
    "QRegion",
    "QSize",
    "QStyle",
    "QStyleFactory",
    "QStyleOptionViewItem",
    "QStyledItemDelegate",
    "QTextCursor",
    "QTextEdit",
    "QTimer",
    "QWidget",
    "Qt",
    "Signal",
    "SmoothScrollDelegate",
    "Tuple",
    "Union",
    "WindowEffect",
    "getCurrentScreenGeometry",
    "getFont",
    "isDarkTheme",
    "motionDuration",
    "themeColor",
    "weakref",
    "widgetReducedMotion",
]
