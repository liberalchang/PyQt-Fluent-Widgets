# coding:utf-8
"""CommandBar and variants.

Implementation modules live under ``_command_bar/`` (M12.3):
- ``_command_bar.binding``: QAction weakref binding and watcher cleanup
- ``_command_bar.overflow``: overflow, separator, priority, and adaptive style helpers
- ``_command_bar.focus``: roving-focus arrow key calculation
- ``_command_bar.widgets``: CommandButton, CommandSeparator, CommandMenu, DockPosition, etc.
"""
from typing import Dict, Iterable, List, Optional, Set, Tuple
from enum import Enum
import weakref

from PySide6.QtCore import Qt, QSize, QRectF, QRect, QPoint, QEvent
from PySide6.QtGui import QAction, QPainter, QColor, QFont, QHoverEvent, QPainterPath, QMouseEvent, QPen
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QApplication, QStyle

from ...common.deprecation import warn_deprecated as _warn_deprecated
from ...common.design_tokens import (
    MotionToken,
    SemanticColor,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
    widgetReducedMotion,
)
from ...common.font import getFont, setFont
from ...common.icon import FluentIcon
from ...common.style_sheet import isDarkTheme, updateDynamicStyle
from ._m3_utils import isQtValid
from .command_manager import formatActionToolTip
from .menu import RoundMenu, MenuAnimationType, ShortcutMenuItemDelegate
from .button import TransparentToggleToolButton
from .tool_tip import ToolTipFilter
from .flyout import FlyoutViewBase
from ._command_bar.binding import (
    disconnectBarActionWatchers as _disconnectBarActionWatchers,
    normalizeActionMeta as _normalizeActionMeta,
)
from ._command_bar.focus import resolveArrowTargetIndex as _resolveArrowTargetIndex
from ._command_bar.overflow import (
    buildStableSequence as _buildStableSequence,
    cleanSeparators as _cleanSeparators,
    computeOverflowSelection as _computeOverflowSelection,
    dedupeOverflowEntries as _dedupeOverflowEntries,
    hasSeparatorBetween as _hasSeparatorBetween,
    resolveAdaptiveButtonStyle as _resolveAdaptiveButtonStyle,
    resolveButtonStyleForAction as _resolveButtonStyleForAction,
)
from ._command_bar.widgets import (
    CommandButton,
    CommandMenu,
    CommandMenuItemDelegate,
    CommandSeparator,
    CommandToolTipFilter,
    DockPosition,
    MoreActionsButton,
)


class CommandBar(QFrame):
    """ Command bar """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._orientation = Qt.Horizontal
        self._widgets = []  # type: List[QWidget]
        self._hiddenWidgets = []  # type: List[QWidget]
        self._hiddenActions = []  # type: List[QAction]
        self._actionMeta = {}  # type: Dict[int, Dict[str, object]]
        self._actionDestroyedSlots = {}  # type: Dict[int, Tuple[weakref.ref, object]]
        self._priorityOverflowEnabled = False
        self._adaptiveDisplayMode = False
        self._adaptiveCompactWidth = 420
        self._effectiveButtonStyle = Qt.ToolButtonIconOnly
        self._inAdaptiveStylePass = False
        self._openMoreMenuRef = None

        self._menuAnimation = MenuAnimationType.DROP_DOWN
        self._toolButtonStyle = Qt.ToolButtonIconOnly
        self._hasExplicitSpacing = False
        self._hasExplicitIconSize = False
        self._hasExplicitFont = False
        self._iconSize = QSize(
            designMetric("commandIconSize", widget=self, default=16),
            designMetric("commandIconSize", widget=self, default=16),
        )
        self._isButtonTight = False
        self._spacing = designMetric("commandSpacing", widget=self, default=4)

        self.moreButton = MoreActionsButton(self)
        self.moreButton._setCommandBar(self)
        self.moreButton.clicked.connect(self._showMoreActionsMenu)
        self.moreButton.hide()

        super().setFont(getFont(designMetric("commandFontSize", widget=self, default=12)))
        self.setAttribute(Qt.WA_TranslucentBackground)
        designTokens.subscribe(self, self._onDesignTokensChanged)
        destroyed_slots = self._actionDestroyedSlots
        self.destroyed.connect(lambda _obj=None, slots=destroyed_slots: _disconnectBarActionWatchers(slots))

    def _onDesignTokensChanged(self):
        self._applyDesignTokens()

    def changeEvent(self, e):
        if not isQtValid(self):
            return
        super().changeEvent(e)
        if e.type() == QEvent.ParentChange:
            if hasattr(self, '_text') or hasattr(self, 'moreButton'):
                self._applyDesignTokens()

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        if not self._hasExplicitSpacing:
            self._spacing = designMetric("commandSpacing", widget=self, default=4)
        if not self._hasExplicitIconSize:
            sz = designMetric("commandIconSize", widget=self, default=16)
            self._iconSize = QSize(sz, sz)
        if not self._hasExplicitFont:
            super().setFont(getFont(designMetric("commandFontSize", widget=self, default=12)))

        for w in self._widgets:
            if isinstance(w, CommandButton):
                w._applyDesignTokens()
            elif isinstance(w, CommandSeparator):
                w._onDesignTokensChanged()

        self.moreButton._applyDesignTokens()
        if hasattr(self, '_updateDragHandle'):
            self._updateDragHandle()
        self._updateBarThickness()
        self.updateGeometry()
        self._updateFocusStops()
        self.update()

    def _updateBarThickness(self):
        if not self._widgets:
            return
        active = self._layoutWidgets() or self._widgets
        if self._orientation == Qt.Horizontal:
            height = max(w.height() for w in active)
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                height = max(height, self._dragHandleRect.height())
            self.setFixedHeight(height)
            self.setMaximumWidth(16777215)
        else:
            width = max(w.width() for w in active)
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                width = max(width, self._dragHandleRect.width())
            self.setFixedWidth(width)
            self.setMaximumHeight(16777215)

    def _watchActionDestroyed(self, action: QAction):
        aid = id(action)
        if aid in self._actionDestroyedSlots:
            return
        bar_ref = weakref.ref(self)

        def _on_destroyed(_obj=None):
            bar = bar_ref()
            if bar is not None and isQtValid(bar):
                bar._onTrackedActionDestroyed(aid)

        action.destroyed.connect(_on_destroyed)
        self._actionDestroyedSlots[aid] = (weakref.ref(action), _on_destroyed)

    def _unwatchActionDestroyed(self, action: QAction):
        aid = id(action)
        entry = self._actionDestroyedSlots.pop(aid, None)
        if not entry:
            return
        act_ref, slot = entry
        act = act_ref()
        if act is not None and isQtValid(act):
            try:
                act.destroyed.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _syncOpenMoreMenuAfterRemoval(self, removedAction: Optional[QAction] = None):
        ref = self._openMoreMenuRef
        menu = ref() if ref is not None else None
        if menu is None or not isQtValid(menu) or not menu.isVisible():
            return
        if removedAction is not None and isQtValid(removedAction):
            menu.removeAction(removedAction)
        valid_ids = {
            id(e) for e in self._collectOverflowMenuEntries() if isinstance(e, QAction)
        }
        for act in list(menu.menuActions()):
            if not isQtValid(act) or id(act) not in valid_ids:
                menu.removeAction(act)
        if not any(isQtValid(a) and a.isVisible() for a in menu.menuActions()):
            menu.close()

    def _onTrackedActionDestroyed(self, actionId: int):
        self._actionDestroyedSlots.pop(actionId, None)
        self._actionMeta.pop(actionId, None)
        self._hiddenActions = [a for a in self._hiddenActions if id(a) != actionId and isQtValid(a)]
        removed_widgets = []
        for w in list(self._widgets):
            if not isQtValid(w):
                self._widgets.remove(w)
                continue
            if isinstance(w, CommandButton):
                act = w._action
                if act is None or id(act) == actionId or not isQtValid(act):
                    removed_widgets.append(w)
        for w in removed_widgets:
            self._widgets.remove(w)
            if w in self._hiddenWidgets:
                self._hiddenWidgets.remove(w)
            w._setCommandBar(None)
            w.detachAction()
            w.hide()
            w.setParent(None)
            w.deleteLater()
        if isQtValid(self):
            self._updateBarThickness()
            self.updateGeometry()
            self._syncOpenMoreMenuAfterRemoval()
            self._updateFocusStops()

    def _pruneDeadActions(self):
        dead_ids = set()
        for a in list(self._hiddenActions):
            if not isQtValid(a):
                dead_ids.add(id(a))
        for w in list(self._widgets):
            if not isQtValid(w):
                self._widgets.remove(w)
                continue
            if isinstance(w, CommandButton):
                act = w._action
                if act is not None and not isQtValid(act):
                    dead_ids.add(id(act))
        for aid in dead_ids:
            self._onTrackedActionDestroyed(aid)

    def _isWidgetActionHidden(self, widget: QWidget) -> bool:
        if not isQtValid(widget):
            return True
        if isinstance(widget, CommandButton):
            act = widget.action()
            if act is not None and not act.isVisible():
                return True
        return False

    def _layoutWidgets(self) -> List[QWidget]:
        return [w for w in self._widgets if isQtValid(w) and not self._isWidgetActionHidden(w)]

    def _visibleHiddenActions(self) -> List[QAction]:
        return [a for a in self._hiddenActions if isQtValid(a) and a.isVisible()]

    def _metaForAction(self, action: QAction) -> Dict[str, object]:
        return self._actionMeta.get(id(action), _normalizeActionMeta())

    def _shouldUsePriorityOverflow(self, candidates: List[QWidget]) -> bool:
        if self._priorityOverflowEnabled:
            return True
        for w in candidates:
            if isinstance(w, CommandButton):
                act = w.action()
                if act is not None:
                    meta = self._metaForAction(act)
                    if meta.get("pinned") or meta.get("priority", 0) != 0:
                        return True
        return False

    def _cleanSeparators(self, widgets: List[QWidget]) -> List[QWidget]:
        """Drop leading, trailing, and consecutive separators."""
        return _cleanSeparators(widgets, lambda w: isinstance(w, CommandSeparator))

    def _hasSeparatorBetween(self, all_widgets: List[QWidget], prev_idx: int, cur_idx: int) -> bool:
        return _hasSeparatorBetween(all_widgets, prev_idx, cur_idx, lambda w: isinstance(w, CommandSeparator))

    def _styleForButtonInAdaptiveMode(self, button: CommandButton, base_style: Qt.ToolButtonStyle) -> Qt.ToolButtonStyle:
        act = button.action()
        has_icon = act is not None and not act.icon().isNull()
        return _resolveButtonStyleForAction(base_style, hasIcon=has_icon, text=button.text())

    def _updateAdaptiveStyle(self, layout_widgets: List[QWidget]):
        """Switch button display style between text+icon (wide/medium) and icon-only (narrow).

        Buttons whose QAction has no icon fall back to TextOnly in narrow mode so they never render blank.
        """
        target_style = _resolveAdaptiveButtonStyle(
            self._toolButtonStyle,
            availableWidth=self.width(),
            compactWidth=self._adaptiveCompactWidth,
            adaptiveEnabled=self._adaptiveDisplayMode,
            isHorizontal=self._orientation == Qt.Horizontal,
        )

        changed = target_style != self._effectiveButtonStyle
        self._effectiveButtonStyle = target_style
        self._inAdaptiveStylePass = True
        try:
            for w in self.commandButtons:
                btn_style = (
                    self._styleForButtonInAdaptiveMode(w, target_style)
                    if (self._adaptiveDisplayMode and self._orientation == Qt.Horizontal)
                    else target_style
                )
                if w.toolButtonStyle() != btn_style:
                    w.setToolButtonStyle(btn_style)
                    changed = True
        finally:
            self._inAdaptiveStylePass = False
        if changed:
            self._updateBarThickness()

    # ------------------------------------------------------------------
    # Metadata & adaptive display configuration
    # ------------------------------------------------------------------
    def setActionPriority(self, action: QAction, priority: int):
        if action is None or not isQtValid(action):
            return
        meta = self._actionMeta.setdefault(id(action), _normalizeActionMeta())
        val = int(priority)
        if meta["priority"] != val:
            meta["priority"] = val
            self.updateGeometry()

    def actionPriority(self, action: QAction) -> int:
        if action is None or not isQtValid(action):
            return 0
        return int(self._metaForAction(action).get("priority", 0))

    def setActionPinned(self, action: QAction, pinned: bool):
        if action is None or not isQtValid(action):
            return
        meta = self._actionMeta.setdefault(id(action), _normalizeActionMeta())
        val = bool(pinned)
        if meta["pinned"] != val:
            meta["pinned"] = val
            self.updateGeometry()

    def isActionPinned(self, action: QAction) -> bool:
        if action is None or not isQtValid(action):
            return False
        return bool(self._metaForAction(action).get("pinned", False))

    def setActionGroup(self, action: QAction, group: str):
        if action is None or not isQtValid(action):
            return
        meta = self._actionMeta.setdefault(id(action), _normalizeActionMeta())
        meta["group"] = str(group or "")

    def actionGroup(self, action: QAction) -> str:
        if action is None or not isQtValid(action):
            return ""
        return str(self._metaForAction(action).get("group", ""))

    def setActionMetadata(
        self,
        action: QAction,
        *,
        priority: Optional[int] = None,
        pinned: Optional[bool] = None,
        group: Optional[str] = None,
    ):
        if action is None or not isQtValid(action):
            return
        meta = self._actionMeta.setdefault(id(action), _normalizeActionMeta())
        changed = False
        if priority is not None and meta["priority"] != int(priority):
            meta["priority"] = int(priority)
            changed = True
        if pinned is not None and meta["pinned"] != bool(pinned):
            meta["pinned"] = bool(pinned)
            changed = True
        if group is not None and meta["group"] != str(group or ""):
            meta["group"] = str(group or "")
        if changed:
            self.updateGeometry()

    def setPriorityOverflowEnabled(self, enabled: bool):
        enabled = bool(enabled)
        if self._priorityOverflowEnabled != enabled:
            self._priorityOverflowEnabled = enabled
            self.updateGeometry()

    def isPriorityOverflowEnabled(self) -> bool:
        return self._priorityOverflowEnabled

    def setAdaptiveDisplayMode(self, enabled: bool):
        enabled = bool(enabled)
        if self._adaptiveDisplayMode == enabled:
            return
        self._adaptiveDisplayMode = enabled
        self._updateAdaptiveStyle(self._layoutWidgets())
        self.updateGeometry()

    def isAdaptiveDisplayMode(self) -> bool:
        return self._adaptiveDisplayMode

    def setAdaptiveBreakpoints(self, compactWidth: int):
        """Set the width threshold (px) below which adaptive mode collapses icon-bearing buttons to icon-only.

        Wide vs. medium overflow is determined automatically from the available width and item priorities.
        """
        self._adaptiveCompactWidth = max(0, int(compactWidth))
        if self._adaptiveDisplayMode:
            self._updateAdaptiveStyle(self._layoutWidgets())
            self.updateGeometry()

    def adaptiveCompactWidth(self) -> int:
        return self._adaptiveCompactWidth

    def effectiveToolButtonStyle(self) -> Qt.ToolButtonStyle:
        return self._effectiveButtonStyle

    def overflowButtons(self) -> List[CommandButton]:
        return [w for w in self._hiddenWidgets if isinstance(w, CommandButton) and isQtValid(w)]

    def moreActions(self) -> List[QAction]:
        """Return deduplicated actions currently routed into the overflow 'more' menu."""
        entries = self._collectOverflowMenuEntries()
        return [e for e in entries if isinstance(e, QAction)]

    def _onButtonStateChanged(self):
        if self._adaptiveDisplayMode and self._orientation == Qt.Horizontal and not self._inAdaptiveStylePass:
            self._updateAdaptiveStyle(self._layoutWidgets())
        self._updateBarThickness()
        self.updateGeometry()
        self._updateFocusStops()

    def _orderedFocusableButtons(self) -> List[CommandButton]:
        ordered = []
        for w in self._layoutWidgets():
            if (
                isinstance(w, CommandButton)
                and w not in self._hiddenWidgets
                and w.isEnabled()
                and not w.isHidden()
            ):
                ordered.append(w)
        if (
            not self.moreButton.isHidden()
            and self.moreButton.isEnabled()
        ):
            ordered.append(self.moreButton)
        return ordered

    def _setActiveFocusStop(self, activeBtn: CommandButton):
        all_btns = self.commandButtons + [self.moreButton]
        if activeBtn is not None and (not activeBtn.isEnabled() or activeBtn.isHidden()):
            activeBtn = None

        for btn in all_btns:
            if not btn.isEnabled():
                btn.setFocusPolicy(Qt.ClickFocus)
                continue
            btn.setFocusPolicy(Qt.StrongFocus if btn is activeBtn else Qt.ClickFocus)

        if activeBtn is not None:
            self.setFocusProxy(activeBtn)
            self.setFocusPolicy(Qt.StrongFocus)
        else:
            self.setFocusProxy(None)
            self.setFocusPolicy(Qt.NoFocus)

    def _updateFocusStops(self):
        ordered = self._orderedFocusableButtons()
        if not ordered:
            self._setActiveFocusStop(None)
            return
        cur_proxy = self.focusProxy()
        if isinstance(cur_proxy, CommandButton) and cur_proxy in ordered:
            active = cur_proxy
        else:
            active = ordered[0]
        self._setActiveFocusStop(active)

    def _handleArrowKey(self, currentBtn: CommandButton, key: int) -> bool:
        ordered = self._orderedFocusableButtons()
        if not ordered or currentBtn not in ordered:
            return False

        target_idx = _resolveArrowTargetIndex(
            len(ordered),
            ordered.index(currentBtn),
            key,
            self._orientation == Qt.Horizontal,
        )
        if target_idx is None:
            return False

        target = ordered[target_idx]
        self._setActiveFocusStop(target)
        target.setFocus(Qt.OtherFocusReason)
        return True

    def setOrientation(self, orientation: Qt.Orientation):
        """ Set command bar orientation """
        if self._orientation == orientation:
            return

        self._orientation = orientation

        # Update separators orientation
        for widget in self._widgets:
            if isinstance(widget, CommandSeparator):
                widget.setOrientation(orientation)

        # Update fixed size based on orientation - 考虑拖动区域
        if self._widgets:
            if orientation == Qt.Horizontal:
                height = max(w.height() for w in self._widgets)
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                    height = max(height, self._dragHandleRect.height())
                self.setFixedHeight(height)
                self.setMaximumWidth(16777215)
            else:
                width = max(w.width() for w in self._widgets)
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                    width = max(width, self._dragHandleRect.width())
                self.setFixedWidth(width)
                self.setMaximumHeight(16777215)

        self.updateGeometry()

    def orientation(self):
        """ Get command bar orientation """
        return self._orientation

    def setSpacing(self, spacing: int):
        self._hasExplicitSpacing = True
        if spacing == self._spacing:
            return

        self._spacing = spacing
        self.updateGeometry()

    def setSpaing(self, spacing: int):
        """Deprecated alias for setSpacing, kept for backward compatibility."""
        _warn_deprecated(
            "CommandBar.setSpaing",
            "CommandBar.setSpacing",
            details="拼写兼容别名，建议改为 setSpacing。",
            stacklevel=3,
        )
        self.setSpacing(spacing)

    def spacing(self):
        return self._spacing

    def addAction(self, action: QAction, *, priority: int = 0, pinned: bool = False, group: str = ""):
        """ add action """
        if action is None or not isQtValid(action):
            return None
        if action in self.actions():
            if priority != 0 or pinned or group:
                self.setActionMetadata(action, priority=priority, pinned=pinned, group=group)
            return None

        self._actionMeta[id(action)] = _normalizeActionMeta(priority=priority, pinned=pinned, group=group)
        self._watchActionDestroyed(action)
        button = self._createButton(action)
        self._insertWidgetToLayout(-1, button)
        super().addAction(action)
        return button

    def addActions(self, actions: Iterable[QAction]):
        for action in actions:
            self.addAction(action)

    def addHiddenAction(self, action: QAction):
        """ add hidden action """
        if action is None or not isQtValid(action) or action in self.actions():
            return

        self._watchActionDestroyed(action)
        self._hiddenActions.append(action)
        super().addAction(action)
        self.updateGeometry()

    def addHiddenActions(self, actions: List[QAction]):
        """ add hidden action """
        for action in actions:
            self.addHiddenAction(action)

    def insertAction(self, before: QAction, action: QAction, *, priority: int = 0, pinned: bool = False, group: str = ""):
        if (
            before is None
            or not isQtValid(before)
            or action is None
            or not isQtValid(action)
            or before not in self.actions()
            or action in self.actions()
        ):
            return None

        index = -1
        for i, w in enumerate(self._widgets):
            if isinstance(w, CommandButton) and w.action() is before:
                index = i
                break

        self._actionMeta[id(action)] = _normalizeActionMeta(priority=priority, pinned=pinned, group=group)
        self._watchActionDestroyed(action)
        button = self._createButton(action)
        self._insertWidgetToLayout(index, button)
        super().insertAction(before, action)
        return button

    def addSeparator(self):
        self.insertSeparator(-1)

    def insertSeparator(self, index: int):
        separator = CommandSeparator(self)
        separator.setOrientation(self._orientation)
        self._insertWidgetToLayout(index, separator)

    def addWidget(self, widget: QWidget):
        """ add widget to command bar """
        self._insertWidgetToLayout(-1, widget)

    def removeAction(self, action: QAction):
        if action is None or not isQtValid(action):
            self._pruneDeadActions()
            return
        if action not in self.actions():
            return

        for w in self.commandButtons:
            if w.action() is action:
                self._widgets.remove(w)
                if w in self._hiddenWidgets:
                    self._hiddenWidgets.remove(w)
                w._setCommandBar(None)
                w.detachAction()
                w.hide()
                w.setParent(None)
                w.deleteLater()
                break

        if action in self._hiddenActions:
            self._hiddenActions.remove(action)

        self._actionMeta.pop(id(action), None)
        self._unwatchActionDestroyed(action)
        super().removeAction(action)
        self.updateGeometry()
        self._syncOpenMoreMenuAfterRemoval(action)
        self._updateFocusStops()

    def removeWidget(self, widget: QWidget):
        if widget not in self._widgets:
            return

        self._widgets.remove(widget)
        if widget in self._hiddenWidgets:
            self._hiddenWidgets.remove(widget)
        if isinstance(widget, CommandButton):
            widget._setCommandBar(None)
        self.updateGeometry()
        self._updateFocusStops()

    def removeHiddenAction(self, action: QAction):
        if action is None or not isQtValid(action):
            self._pruneDeadActions()
            return
        if action in self._hiddenActions:
            self._hiddenActions.remove(action)
            self._actionMeta.pop(id(action), None)
            self._unwatchActionDestroyed(action)
            super().removeAction(action)
            self.updateGeometry()
            self._syncOpenMoreMenuAfterRemoval(action)

    def setToolButtonStyle(self, style: Qt.ToolButtonStyle):
        """ set the style of tool button """
        if self.toolButtonStyle() == style and not self._adaptiveDisplayMode:
            return

        self._toolButtonStyle = style
        if self._adaptiveDisplayMode and self._orientation == Qt.Horizontal:
            self._updateAdaptiveStyle(self._layoutWidgets())
            self.updateGeometry()
            return
        self._effectiveButtonStyle = style
        for w in self.commandButtons:
            w.setToolButtonStyle(style)
        self._updateBarThickness()
        self.updateGeometry()

    def toolButtonStyle(self):
        return self._toolButtonStyle

    def setButtonTight(self, isTight: bool):
        if self.isButtonTight() == isTight:
            return

        self._isButtonTight = isTight

        for w in self.commandButtons:
            w.setTight(isTight)

        self.updateGeometry()

    def isButtonTight(self):
        return self._isButtonTight

    def setIconSize(self, size: QSize):
        self._hasExplicitIconSize = True
        if size == self._iconSize:
            return

        self._iconSize = size
        for w in self.commandButtons:
            w.setIconSize(size)
        self.updateGeometry()

    def iconSize(self):
        return self._iconSize

    def resizeEvent(self, e):
        self.updateGeometry()

    def _createButton(self, action: QAction):
        """ create command button """
        button = CommandButton(self)
        button._setCommandBar(self)
        button.setAction(action)
        style = self._effectiveButtonStyle if self._adaptiveDisplayMode else self.toolButtonStyle()
        button.setToolButtonStyle(style)
        button.setTight(self.isButtonTight())
        if self._hasExplicitIconSize:
            button.setIconSize(self.iconSize())
        if self._hasExplicitFont:
            button.setFont(self.font())
        else:
            button._applyDesignTokens()
        button.resize(button.sizeHint())
        return button

    def _insertWidgetToLayout(self, index: int, widget: QWidget):
        """ add widget to layout """
        widget.setParent(self)
        if not self._isWidgetActionHidden(widget):
            widget.show()
        else:
            widget.hide()

        if index < 0:
            self._widgets.append(widget)
        else:
            self._widgets.insert(index, widget)

        self._updateBarThickness()
        self.updateGeometry()
        self._updateFocusStops()

    def minimumSizeHint(self) -> QSize:
        return self.moreButton.size()

    def updateGeometry(self):
        if not isQtValid(self):
            return
        self._pruneDeadActions()
        self._hiddenWidgets.clear()
        self.moreButton.hide()

        layout_widgets = self._layoutWidgets()
        if self._adaptiveDisplayMode and self._orientation == Qt.Horizontal:
            self._updateAdaptiveStyle(layout_widgets)

        vis_hidden_actions = self._visibleHiddenActions()
        layout_set = set(id(w) for w in layout_widgets)
        for w in self._widgets:
            if isQtValid(w) and id(w) not in layout_set:
                w.hide()

        visibles = self._visibleWidgets()
        visible_set = set(id(w) for w in visibles)
        has_overflow = any(
            not isinstance(w, CommandSeparator) and id(w) not in visible_set
            for w in layout_widgets
        )

        if self._orientation == Qt.Horizontal:
            x = self.contentsMargins().left()
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                x += self._dragHandleRect.width()

            h = self.height()

            for widget in visibles:
                widget.show()
                widget.move(x, (h - widget.height()) // 2)
                x += (widget.width() + self.spacing())

            if vis_hidden_actions or has_overflow:
                self.moreButton.show()
                self.moreButton.move(x, (h - self.moreButton.height()) // 2)
        else:
            y = self.contentsMargins().top()
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                y += self._dragHandleRect.height()

            w = self.width()

            for widget in visibles:
                widget.show()
                widget.move((w - widget.width()) // 2, y)
                y += (widget.height() + self.spacing())

            if vis_hidden_actions or has_overflow:
                self.moreButton.show()
                self.moreButton.move((w - self.moreButton.width()) // 2, y)

        for widget in layout_widgets:
            if id(widget) not in visible_set:
                widget.hide()
                if not isinstance(widget, CommandSeparator):
                    self._hiddenWidgets.append(widget)

        self._updateFocusStops()

    def _measureWidgetsSpan(self, widgets: List[QWidget], includeMore: bool) -> int:
        margins = self.contentsMargins()
        if self._orientation == Qt.Horizontal:
            spans = [w.width() for w in widgets]
            if includeMore:
                spans.append(self.moreButton.width())
            dragHandle = 0
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                dragHandle = self._dragHandleRect.width()
            return margins.left() + margins.right() + dragHandle + sum(spans) + self.spacing() * max(len(spans) - 1, 0)
        else:
            spans = [w.height() for w in widgets]
            if includeMore:
                spans.append(self.moreButton.height())
            dragHandle = 0
            if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                dragHandle = self._dragHandleRect.height()
            return margins.top() + margins.bottom() + dragHandle + sum(spans) + self.spacing() * max(len(spans) - 1, 0)

    def _buildStableSequence(self, layout_widgets: List[QWidget], selected_indices: Set[int]) -> List[QWidget]:
        """Keep selected items in original declaration order and insert only clean separators."""
        return _buildStableSequence(
            layout_widgets,
            selected_indices,
            lambda w: isinstance(w, CommandSeparator),
        )

    def _visibleWidgets(self) -> List[QWidget]:
        """ return the visible widgets in layout """
        layout_widgets = self._layoutWidgets()
        margins = self.contentsMargins()
        is_h = self._orientation == Qt.Horizontal
        if is_h:
            drag_handle = self._dragHandleRect.width() if (hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8) else 0
            fixed_overhead = margins.left() + margins.right() + drag_handle
            avail = self.width()
            more_span = self.moreButton.width()
            item_span = lambda w: w.width()
        else:
            drag_handle = self._dragHandleRect.height() if (hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8) else 0
            fixed_overhead = margins.top() + margins.bottom() + drag_handle
            avail = self.height()
            more_span = self.moreButton.height()
            item_span = lambda w: w.height()

        def _retention_key(idx: int, w: QWidget):
            if isinstance(w, CommandButton):
                act = w.action()
                if act is not None:
                    meta = self._metaForAction(act)
                    return (0 if meta.get("pinned") else 1, -int(meta.get("priority", 0)), idx)
            return (1, 0, idx)

        return _computeOverflowSelection(
            layout_widgets,
            available=avail,
            spacing=self.spacing(),
            fixedOverhead=fixed_overhead,
            moreSpan=more_span,
            hasHiddenActions=bool(self._visibleHiddenActions()),
            usePriority=self._shouldUsePriorityOverflow(layout_widgets),
            itemSpan=item_span,
            isSeparator=lambda w: isinstance(w, CommandSeparator),
            itemRetentionKey=_retention_key,
        )

    def suitableWidth(self):
        cleaned = self._cleanSeparators(self._layoutWidgets())
        widths = [w.width() for w in cleaned]
        if self._visibleHiddenActions():
            widths.append(self.moreButton.width())

        margins = self.contentsMargins()
        dragHandleWidth = 0
        if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
            dragHandleWidth = self._dragHandleRect.width()

        return margins.left() + margins.right() + dragHandleWidth + sum(widths) + self.spacing() * max(len(widths) - 1, 0)

    def suitableHeight(self):
        """ Calculate suitable height for vertical orientation """
        cleaned = self._cleanSeparators(self._layoutWidgets())
        heights = [w.height() for w in cleaned]
        if self._visibleHiddenActions():
            heights.append(self.moreButton.height())

        margins = self.contentsMargins()
        dragHandleHeight = 0
        if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
            dragHandleHeight = self._dragHandleRect.height()

        return margins.top() + margins.bottom() + dragHandleHeight + sum(heights) + self.spacing() * max(len(heights) - 1, 0)

    def resizeToSuitableWidth(self):
        self.setFixedWidth(self.suitableWidth())

    def resizeToSuitableHeight(self):
        """ Resize to suitable height for vertical orientation """
        self.setFixedHeight(self.suitableHeight())

    def setFont(self, font: QFont):
        self._hasExplicitFont = True
        super().setFont(font)
        for button in self.commandButtons:
            button.setFont(font)
        self.updateGeometry()

    @property
    def commandButtons(self):
        return [w for w in self._widgets if isinstance(w, CommandButton)]

    def setMenuDropDown(self, down: bool):
        """ set the animation direction of more actions menu """
        if down:
            self._menuAnimation = MenuAnimationType.DROP_DOWN
        else:
            self._menuAnimation = MenuAnimationType.PULL_UP

    def isMenuDropDown(self):
        return self._menuAnimation == MenuAnimationType.DROP_DOWN

    def _collectOverflowMenuEntries(self) -> List[object]:
        """Collect deduplicated overflow + hidden actions in stable order with clean separators."""
        self._pruneDeadActions()
        hidden_set = set(id(w) for w in self._hiddenWidgets)
        seen_action_ids: Set[int] = set()
        entries: List[object] = []

        for w in self._widgets:
            if not isQtValid(w):
                continue
            if isinstance(w, CommandSeparator):
                if entries and entries[-1] is not None:
                    entries.append(None)  # separator marker
                continue
            if id(w) in hidden_set and isinstance(w, CommandButton):
                act = w.action()
                if act is not None and act.isVisible() and id(act) not in seen_action_ids:
                    seen_action_ids.add(id(act))
                    entries.append(act)

        vis_hidden = self._visibleHiddenActions()
        if vis_hidden:
            if entries and entries[-1] is not None:
                entries.append(None)
            for act in vis_hidden:
                if id(act) not in seen_action_ids:
                    seen_action_ids.add(id(act))
                    entries.append(act)

        return _dedupeOverflowEntries(entries)

    def _populateOverflowMenu(self, menu: CommandMenu) -> bool:
        entries = self._collectOverflowMenuEntries()
        if not any(e is not None for e in entries):
            return False
        for item in entries:
            if item is None:
                menu.addSeparator()
            else:
                menu.addAction(item)
        return True

    def _showMoreActionsMenu(self):
        """ show more actions menu """
        self.moreButton.clearState()

        menu = CommandMenu(self)
        if not self._populateOverflowMenu(menu):
            menu.deleteLater()
            return

        self._openMoreMenuRef = weakref.ref(menu)
        menu_ref = weakref.ref(menu)
        more_ref = weakref.ref(self.moreButton)

        def _onClosed():
            btn = more_ref()
            if btn is not None and isQtValid(btn) and btn.isVisible() and btn.isEnabled():
                cur = QApplication.focusWidget()
                if cur is None:
                    btn.setFocus(Qt.OtherFocusReason)
            m = menu_ref()
            if m is not None and isQtValid(m):
                m.deleteLater()

        menu.closedSignal.connect(_onClosed)

        if self._orientation == Qt.Horizontal:
            x = -menu.width() + menu.layout().contentsMargins().right() + \
                self.moreButton.width() + 18
            if self._menuAnimation == MenuAnimationType.DROP_DOWN:
                y = self.moreButton.height()
            else:
                y = -5
        else:
            x = self.moreButton.width()
            y = -menu.height() + menu.layout().contentsMargins().bottom() + \
                self.moreButton.height() + 18

        pos = self.moreButton.mapToGlobal(QPoint(x, y))
        useAni = not widgetReducedMotion(self)
        menu.exec(pos, ani=useAni, aniType=self._menuAnimation)


class CommandViewMenu(CommandMenu):
    """ Command view menu """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view.setObjectName('commandListWidget')

    def setDropDown(self, down: bool, long=False):
        self.view.setProperty('dropDown', down)
        self.view.setProperty('long', long)
        updateDynamicStyle(self.view)

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        return super().exec(pos, ani, aniType)


class CommandViewBar(CommandBar):
    """ Command view bar """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMenuDropDown(True)

    def setMenuDropDown(self, down: bool):
        """ set the animation direction of more actions menu """
        if down:
            self._menuAnimation = MenuAnimationType.FADE_IN_DROP_DOWN
        else:
            self._menuAnimation = MenuAnimationType.FADE_IN_PULL_UP

    def isMenuDropDown(self):
        return self._menuAnimation == MenuAnimationType.FADE_IN_DROP_DOWN

    def _showMoreActionsMenu(self):
        self.moreButton.clearState()

        menu = CommandViewMenu(self)
        if not self._populateOverflowMenu(menu):
            menu.deleteLater()
            return

        self._openMoreMenuRef = weakref.ref(menu)
        menu_ref = weakref.ref(menu)

        # adjust the shape of view
        view = self.parent()  # type: CommandBarView
        view_ref = weakref.ref(view) if view is not None else None
        if view is not None:
            view.setMenuVisible(True)

        def _onClosed():
            v = view_ref() if view_ref is not None else None
            if v is not None and isQtValid(v):
                v.setMenuVisible(False)
            m = menu_ref()
            if m is not None and isQtValid(m):
                m.deleteLater()

        menu.closedSignal.connect(_onClosed)
        menu.setDropDown(self.isMenuDropDown(), menu.view.width() > view.width()+5)

        if menu.view.width() < view.width():
            menu.view.setFixedWidth(view.width())
            menu.adjustSize()

        x = -menu.width() + menu.layout().contentsMargins().right() + \
            self.moreButton.width() + 18
        if self.isMenuDropDown():
            y = self.moreButton.height()
        else:
            y = -13
            menu.setShadowEffect(0, (0, 0), QColor(Qt.transparent))
            menu.layout().setContentsMargins(12, 20, 12, 8)

        pos = self.moreButton.mapToGlobal(QPoint(x, y))
        useAni = not widgetReducedMotion(self)
        menu.exec(pos, ani=useAni, aniType=self._menuAnimation)


class CommandBarView(FlyoutViewBase):
    """ Command bar view """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self.bar = CommandViewBar(self)
        self.hBoxLayout = QHBoxLayout(self)

        self.hBoxLayout.setContentsMargins(6, 6, 6, 6)
        self.hBoxLayout.addWidget(self.bar)
        self.hBoxLayout.setSizeConstraint(QHBoxLayout.SetMinAndMaxSize)

        self.setButtonTight(True)
        self.setIconSize(QSize(14, 14))

        self._isMenuVisible = False
        designTokens.subscribe(self, self.update)

    def setMenuVisible(self, isVisible):
        self._isMenuVisible = isVisible
        self.update()

    def addWidget(self, widget: QWidget):
        self.bar.addWidget(widget)

    def setSpacing(self, spacing: int):
        self.bar.setSpacing(spacing)

    def setSpaing(self, spacing: int):
        """Deprecated alias for setSpacing, kept for backward compatibility."""
        _warn_deprecated(
            "CommandBarView.setSpaing",
            "CommandBarView.setSpacing",
            details="拼写兼容别名，建议改为 setSpacing。",
            stacklevel=3,
        )
        self.setSpacing(spacing)

    def spacing(self):
        return self.bar.spacing()

    def addAction(self, action: QAction, *, priority: int = 0, pinned: bool = False, group: str = ""):
        return self.bar.addAction(action, priority=priority, pinned=pinned, group=group)

    def addActions(self, actions: Iterable[QAction]):
        self.bar.addActions(actions)

    def addHiddenAction(self, action: QAction):
        self.bar.addHiddenAction(action)

    def addHiddenActions(self, actions: List[QAction]):
        self.bar.addHiddenActions(actions)

    def insertAction(self, before: QAction, action: QAction, *, priority: int = 0, pinned: bool = False, group: str = ""):
        return self.bar.insertAction(before, action, priority=priority, pinned=pinned, group=group)

    def setActionPriority(self, action: QAction, priority: int):
        self.bar.setActionPriority(action, priority)

    def setActionPinned(self, action: QAction, pinned: bool):
        self.bar.setActionPinned(action, pinned)

    def setActionGroup(self, action: QAction, group: str):
        self.bar.setActionGroup(action, group)

    def setActionMetadata(self, action: QAction, *, priority=None, pinned=None, group=None):
        self.bar.setActionMetadata(action, priority=priority, pinned=pinned, group=group)

    def setPriorityOverflowEnabled(self, enabled: bool):
        self.bar.setPriorityOverflowEnabled(enabled)

    def isPriorityOverflowEnabled(self) -> bool:
        return self.bar.isPriorityOverflowEnabled()

    def setAdaptiveDisplayMode(self, enabled: bool):
        self.bar.setAdaptiveDisplayMode(enabled)

    def isAdaptiveDisplayMode(self) -> bool:
        return self.bar.isAdaptiveDisplayMode()

    def setAdaptiveBreakpoints(self, compactWidth: int):
        self.bar.setAdaptiveBreakpoints(compactWidth)

    def addSeparator(self):
        self.bar.addSeparator()

    def insertSeparator(self, index: int):
        self.bar.insertSeparator(index)

    def removeAction(self, action: QAction):
        self.bar.removeAction(action)

    def removeWidget(self, widget: QWidget):
        self.bar.removeWidget(widget)

    def removeHiddenAction(self, action: QAction):
        self.bar.removeHiddenAction(action)

    def setToolButtonStyle(self, style: Qt.ToolButtonStyle):
        self.bar.setToolButtonStyle(style)

    def toolButtonStyle(self):
        return self.bar.toolButtonStyle()

    def setButtonTight(self, isTight: bool):
        self.bar.setButtonTight(isTight)

    def isButtonTight(self):
        return self.bar.isButtonTight()

    def setIconSize(self, size: QSize):
        self.bar.setIconSize(size)

    def iconSize(self):
        return self.bar.iconSize()

    def setFont(self, font: QFont):
        self.bar.setFont(font)

    def setMenuDropDown(self, down: bool):
        self.bar.setMenuDropDown(down)

    def suitableWidth(self):
        m = self.contentsMargins()
        return m.left() + m.right() + self.bar.suitableWidth()

    def resizeToSuitableWidth(self):
        self.bar.resizeToSuitableWidth()
        self.setFixedWidth(self.suitableWidth())

    def actions(self):
        return self.bar.actions()

    def paintEvent(self, e):
        painter = QPainter(self)
        try:
            painter.setRenderHints(QPainter.Antialiasing)

            radius = designMetric("overlayRadius", widget=self, default=8)
            path = QPainterPath()
            path.setFillRule(Qt.WindingFill)
            path.addRoundedRect(QRectF(self.rect().adjusted(1, 1, -1, -1)), radius, radius)

            if self._isMenuVisible:
                y = self.height() - 10 if self.bar.isMenuDropDown() else 1
                path.addRect(1, y, self.width() - 2, 9)

            painter.setBrush(semanticColor(SemanticColor.BG_ELEVATED, widget=self))
            painter.setPen(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
            painter.drawPath(path.simplified())
        finally:
            if painter.isActive():
                painter.end()


class VerticalCommandBar(CommandBar):
    """ Vertical command bar """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setOrientation(Qt.Vertical)


class ResponsiveCommandBar(CommandBar):
    """ Responsive command bar """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._isResponsive = True

    def setResponsive(self, enabled: bool):
        """ Set responsive mode """
        self._isResponsive = enabled
        self.updateGeometry()

    def isResponsive(self):
        """ Get responsive mode """
        return self._isResponsive

    def _visibleWidgets(self) -> List[QWidget]:
        """ return the visible widgets in layout """
        if not self._isResponsive:
            return self._widgets

        return super()._visibleWidgets()


class MovableCommandBar(CommandBar):
    """ Movable command bar with drag and dock functionality """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._dockPosition = DockPosition.TOP
        self._dragStartPos = QPoint()
        self._isDragging = False
        self._dragHandleRect = QRect()
        self._isResponsive = True
        self._isFloating = False
        self._pendingOrientation = None

        self.setMouseTracking(True)
        self._updateDragHandle()
        self.setMinimumSize(100, 40)

    def setResponsive(self, enabled: bool):
        """ Set responsive mode """
        self._isResponsive = enabled
        self.updateGeometry()

    def isResponsive(self):
        """ Get responsive mode """
        return self._isResponsive

    def _visibleWidgets(self) -> List[QWidget]:
        """ return the visible widgets in layout """
        if not self._isResponsive:
            return self._widgets

        return super()._visibleWidgets()

    def setDockPosition(self, position: DockPosition, force=False):
        """ Set dock position """
        if self._dockPosition == position and not force:
            return

        oldOrientation = self.orientation()

        if position in [DockPosition.LEFT, DockPosition.RIGHT]:
            self._pendingOrientation = Qt.Vertical
        else:
            self._pendingOrientation = Qt.Horizontal

        if self._pendingOrientation != oldOrientation:
            self.setOrientation(self._pendingOrientation)
            self.updateGeometry()

        self._dockPosition = position
        self._isFloating = False
        self._updateDragHandle()

        if position in [DockPosition.LEFT, DockPosition.RIGHT]:
            self.resizeToSuitableHeight()
            self.setMaximumWidth(16777215)
        else:
            self.resizeToSuitableWidth()
            self.setMaximumHeight(16777215)

    def dockPosition(self):
        """ Get dock position """
        return self._dockPosition

    def _dragHandleSize(self) -> int:
        return designMetric("commandDragHandleSize", widget=self, default=20)

    def _updateDragHandle(self):
        """ Update drag handle rectangle based on density tokens """
        handleSize = self._dragHandleSize()
        if self.orientation() == Qt.Horizontal:
            self._dragHandleRect = QRect(0, 0, handleSize, self.height())
        else:
            self._dragHandleRect = QRect(0, 0, self.width(), handleSize)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._updateDragHandle()

    def mousePressEvent(self, event: QMouseEvent):
        """ Handle mouse press for dragging """
        if event.button() == Qt.LeftButton and self._dragHandleRect.contains(event.pos()):
            self._isDragging = True
            self._dragStartPos = event.globalPos() - self.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        """ Handle mouse move for dragging """
        if self._isDragging:
            self.setCursor(Qt.ClosedHandCursor)
            newPos = event.globalPos() - self._dragStartPos
            self.move(newPos)

            if self.parent():
                parentRect = self.parent().rect()
                localPos = self.parent().mapFromGlobal(event.globalPos())
                dockThreshold = 80
                distances = {
                    DockPosition.TOP: localPos.y(),
                    DockPosition.BOTTOM: parentRect.height() - localPos.y(),
                    DockPosition.LEFT: localPos.x(),
                    DockPosition.RIGHT: parentRect.width() - localPos.x(),
                }
                closest = min(distances.items(), key=lambda x: x[1])
                if closest[1] < dockThreshold:
                    self._pendingDockPosition = closest[0]
                else:
                    self._pendingDockPosition = None

            event.accept()
        elif self._dragHandleRect.contains(event.pos()):
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """ Handle mouse release after dragging """
        if event.button() == Qt.LeftButton and self._isDragging:
            self._isDragging = False
            self.setCursor(Qt.ArrowCursor)

            if hasattr(self, '_pendingDockPosition') and self._pendingDockPosition:
                self.setDockPosition(self._pendingDockPosition)
                if self.parent():
                    parentRect = self.parent().rect()
                    if self._dockPosition == DockPosition.TOP:
                        self.move(0, 0)
                    elif self._dockPosition == DockPosition.BOTTOM:
                        self.move(0, parentRect.height() - self.height())
                    elif self._dockPosition == DockPosition.LEFT:
                        self.move(0, 0)
                    elif self._dockPosition == DockPosition.RIGHT:
                        self.move(parentRect.width() - self.width(), 0)
                self.updateGeometry()
            else:
                self._isFloating = True

            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, e):
        """ Paint with drag handle indicator - Fluent 2 设计风格 """
        super().paintEvent(e)

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)

        handleSize = self._dragHandleSize()
        bgColor = semanticColor(SemanticColor.BG_HOVER, widget=self)
        borderColor = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        dotColor = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        if self.orientation() == Qt.Horizontal:
            handleRect = QRect(2, 4, handleSize - 4, self.height() - 8)
            painter.fillRect(handleRect, bgColor)
            if self._isDragging or self._dragHandleRect.contains(self.mapFromGlobal(self.cursor().pos())):
                painter.setPen(QPen(borderColor, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(handleRect, 3, 3)

            painter.setPen(QPen(dotColor, 2, Qt.SolidLine, Qt.RoundCap))
            dotSpacing = max(4, handleSize // 3)
            dotY = self.height() // 2 - dotSpacing
            cx = handleSize // 2
            xOffset = max(2, handleSize // 6)
            for row in range(3):
                y = dotY + row * dotSpacing
                painter.drawPoint(cx - xOffset, y)
                painter.drawPoint(cx + xOffset, y)
        else:
            handleRect = QRect(4, 2, self.width() - 8, handleSize - 4)
            painter.fillRect(handleRect, bgColor)
            if self._isDragging or self._dragHandleRect.contains(self.mapFromGlobal(self.cursor().pos())):
                painter.setPen(QPen(borderColor, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(handleRect, 3, 3)

            painter.setPen(QPen(dotColor, 2, Qt.SolidLine, Qt.RoundCap))
            dotSpacing = max(4, handleSize // 3)
            dotX = self.width() // 2 - dotSpacing
            cy = handleSize // 2
            yOffset = max(2, handleSize // 6)
            for col in range(3):
                x = dotX + col * dotSpacing
                painter.drawPoint(x, cy - yOffset)
                painter.drawPoint(x, cy + yOffset)


__all__ = [
    # Historical public classes/enums
    "CommandButton",
    "CommandToolTipFilter",
    "MoreActionsButton",
    "CommandSeparator",
    "CommandMenuItemDelegate",
    "CommandMenu",
    "CommandBar",
    "CommandViewMenu",
    "CommandViewBar",
    "CommandBarView",
    "DockPosition",
    "VerticalCommandBar",
    "ResponsiveCommandBar",
    "MovableCommandBar",
    # Historical baseline re-exports (32106e2 wildcard compatibility)
    "Dict",
    "Enum",
    "FluentIcon",
    "FlyoutViewBase",
    "Iterable",
    "List",
    "MenuAnimationType",
    "MotionToken",
    "Optional",
    "QAction",
    "QApplication",
    "QColor",
    "QEvent",
    "QFont",
    "QFrame",
    "QHBoxLayout",
    "QHoverEvent",
    "QMouseEvent",
    "QPainter",
    "QPainterPath",
    "QPen",
    "QPoint",
    "QRect",
    "QRectF",
    "QSize",
    "QStyle",
    "QWidget",
    "Qt",
    "RoundMenu",
    "SemanticColor",
    "Set",
    "ShortcutMenuItemDelegate",
    "ToolTipFilter",
    "TransparentToggleToolButton",
    "Tuple",
    "designMetric",
    "designTokens",
    "formatActionToolTip",
    "getFont",
    "isDarkTheme",
    "isQtValid",
    "motionDuration",
    "semanticColor",
    "setFont",
    "updateDynamicStyle",
    "weakref",
    "widgetReducedMotion",
]
