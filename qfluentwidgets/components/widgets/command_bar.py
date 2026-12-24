# coding:utf-8
from typing import Dict, Iterable, List, Optional, Set, Tuple
from enum import Enum
import weakref

from PySide6.QtCore import Qt, QSize, QRectF, QRect, QPoint, QEvent
from PySide6.QtGui import QAction, QPainter, QColor, QFont, QHoverEvent, QPainterPath, QMouseEvent, QPen
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QApplication, QStyle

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


class CommandButton(TransparentToggleToolButton):
    """ Command button

    Constructors
    ------------
    * CommandButton(`parent`: QWidget = None)
    * CommandButton(`icon`: QIcon | str | FluentIconBase = None, `parent`: QWidget = None)
    """

    def _postInit(self):
        super()._postInit()
        self.setCheckable(False)
        self.setToolButtonStyle(Qt.ToolButtonIconOnly)

        self._text = ''
        self._action = None
        self._actionConnections = []
        self._isTight = False
        self._hasExplicitFont = False
        self._hasExplicitIconSize = False
        self._commandBarRef = None
        self._applyDesignTokens()
        designTokens.subscribe(self, self._onDesignTokensChanged)
        self.destroyed.connect(lambda _obj=None, btn=self: btn.detachAction())

    def _setCommandBar(self, bar):
        self._commandBarRef = weakref.ref(bar) if bar is not None else None

    def _commandBar(self):
        return self._commandBarRef() if self._commandBarRef is not None else None

    def _onDesignTokensChanged(self):
        self._applyDesignTokens()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ParentChange:
            if hasattr(self, '_text') or hasattr(self, 'moreButton'):
                self._applyDesignTokens()

    def _applyDesignTokens(self):
        if not self._hasExplicitFont:
            fontSize = designMetric("commandFontSize", widget=self, default=12)
            super().setFont(getFont(fontSize))
        if not self._hasExplicitIconSize:
            sz = designMetric("commandIconSize", widget=self, default=16)
            super().setIconSize(QSize(sz, sz))
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def setFont(self, font: QFont):
        if not hasattr(self, '_text'):
            super().setFont(font)
            return
        self._hasExplicitFont = True
        super().setFont(font)
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def setIconSize(self, size: QSize):
        if not hasattr(self, '_hasExplicitIconSize'):
            super().setIconSize(size)
            return
        self._hasExplicitIconSize = True
        super().setIconSize(size)
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def setTight(self, isTight: bool):
        self._isTight = isTight
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def isTight(self):
        return self._isTight

    def setToolButtonStyle(self, style: Qt.ToolButtonStyle):
        super().setToolButtonStyle(style)
        if hasattr(self, '_text'):
            self.resize(self.sizeHint())
            self.updateGeometry()
            self.update()

    def sizeHint(self) -> QSize:
        h = designMetric("commandButtonHeight", widget=self, default=34)
        if self.isIconOnly():
            w = (
                designMetric("commandTightWidth", widget=self, default=36)
                if self.isTight()
                else designMetric("commandIconOnlyWidth", widget=self, default=48)
            )
            return QSize(w, h)

        # get the advance width of text (accurate for CJK)
        tw = self.fontMetrics().horizontalAdvance(self.text())
        padX = designMetric("commandTextPaddingX", widget=self, default=16)

        style = self.toolButtonStyle()
        if style == Qt.ToolButtonTextBesideIcon:
            iconPadL = designMetric("commandIconPaddingLeft", widget=self, default=11)
            gap = designMetric("commandIconTextGap", widget=self, default=6)
            padR = designMetric("commandTextPaddingRight", widget=self, default=14)
            return QSize(iconPadL + self.iconSize().width() + gap + tw + padR, h)
        if style == Qt.ToolButtonTextOnly:
            return QSize(tw + padX * 2, h)

        underH = designMetric("commandTextUnderIconHeight", widget=self, default=50)
        neededH = self.iconSize().height() + self.fontMetrics().height() + 12
        return QSize(max(tw + padX * 2, designMetric("commandIconOnlyWidth", widget=self, default=48)), max(underH, neededH))

    def isIconOnly(self):
        if not self.text():
            return True

        return self.toolButtonStyle() in [Qt.ToolButtonIconOnly, Qt.ToolButtonFollowStyle]

    def _drawIcon(self, icon, painter, rect):
        pass

    def text(self):
        return self._text

    def setText(self, text: str):
        self._text = text
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def nextCheckState(self):
        # Always keep checked state authoritative from the bound QAction
        # (prevents desync on exclusive QActionGroup re-click).
        action = self._action
        if action is not None and isQtValid(action):
            self.setChecked(action.isChecked())
        else:
            super().nextCheckState()

    def setAction(self, action: QAction):
        if self._action is not None:
            self.detachAction()

        if action is None or not isQtValid(action):
            return

        self._action = action
        self._onActionChanged()

        btn_ref = weakref.ref(self)
        act_ref = weakref.ref(action)

        def _on_clicked():
            act = act_ref()
            btn = btn_ref()
            if act is None or not isQtValid(act):
                return
            act.trigger()
            # Ensure exclusive QActionGroup clicks leave button synced with action state.
            if btn is not None and isQtValid(btn) and isQtValid(act):
                btn.setChecked(act.isChecked())

        def _on_toggled(checked: bool):
            btn = btn_ref()
            if btn is not None and isQtValid(btn):
                btn.setChecked(checked)

        def _on_changed():
            btn = btn_ref()
            if btn is not None and isQtValid(btn):
                btn._onActionChanged()

        def _on_destroyed(_obj=None):
            btn = btn_ref()
            if btn is not None and isQtValid(btn):
                btn._action = None
                btn._actionConnections.clear()

        self.clicked.connect(_on_clicked)
        action.toggled.connect(_on_toggled)
        action.changed.connect(_on_changed)
        action.destroyed.connect(_on_destroyed)
        self._actionConnections = [
            (self, "clicked", _on_clicked),
            (action, "toggled", _on_toggled),
            (action, "changed", _on_changed),
            (action, "destroyed", _on_destroyed),
        ]

        if not getattr(self, '_toolTipFilterInstalled', False):
            self.installEventFilter(CommandToolTipFilter(self, 700))
            self._toolTipFilterInstalled = True

    def detachAction(self):
        """Disconnect current action signals so removed buttons cannot fire or be updated."""
        action = self._action
        conns = list(self._actionConnections)
        self._action = None
        self._actionConnections.clear()
        if not conns and action is None:
            return
        for obj, sig_name, slot in conns:
            if not isQtValid(obj):
                continue
            sig = getattr(obj, sig_name, None)
            if sig is None:
                continue
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _onActionChanged(self):
        action = self.action()
        if action is None or not isQtValid(action):
            return
        self.setIcon(action.icon())
        self.setText(action.text())
        tip = formatActionToolTip(action)
        self.setToolTip(tip)
        self.setAccessibleName(action.text() or action.toolTip())
        self.setEnabled(action.isEnabled())
        self.setCheckable(action.isCheckable())
        self.setChecked(action.isChecked())
        self.setVisible(action.isVisible())
        bar = self._commandBar()
        if bar is not None and isQtValid(bar):
            bar._onButtonStateChanged()

    def action(self):
        act = self._action
        return act if (act is not None and isQtValid(act)) else None

    def focusInEvent(self, e):
        super().focusInEvent(e)
        bar = self._commandBar()
        if bar is not None:
            bar._setActiveFocusStop(self)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def keyPressEvent(self, e):
        key = e.key()
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            if self.isEnabled():
                self.click()
            e.accept()
            return
        if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
            bar = self._commandBar()
            if bar is not None and bar._handleArrowKey(self, key):
                e.accept()
                return
        super().keyPressEvent(e)

    def _drawFocusRect(self, painter: QPainter):
        if not self.hasFocus():
            return
        painter.save()
        color = semanticColor(SemanticColor.FOCUS_RING, widget=self)
        ringW = designMetric("focusRingWidth", widget=self, default=2)
        radius = designMetric("controlRadius", widget=self, default=4)
        painter.setPen(QPen(color, ringW))
        painter.setBrush(Qt.NoBrush)
        inset = max(1.0, ringW / 2.0 + 0.5)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), radius, radius)
        painter.restore()

    def paintEvent(self, e):
        super().paintEvent(e)

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing |
                               QPainter.SmoothPixmapTransform)

        if not self.isChecked():
            painter.setPen(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        else:
            painter.setPen(semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self))

        if not self.isEnabled():
            painter.setOpacity(0.43)
        elif self.isPressed:
            painter.setOpacity(0.63)

        # draw icon and text
        style = self.toolButtonStyle()
        iw, ih = self.iconSize().width(), self.iconSize().height()
        fm = painter.fontMetrics()

        if self.isIconOnly():
            y = (self.height() - ih) / 2
            x = (self.width() - iw) / 2
            super()._drawIcon(self._icon, painter, QRectF(x, y, iw, ih))
        elif style == Qt.ToolButtonTextOnly:
            availW = max(0, self.width() - 8)
            label = fm.elidedText(self.text(), Qt.ElideRight, availW)
            painter.drawText(self.rect(), Qt.AlignCenter, label)
        elif style == Qt.ToolButtonTextBesideIcon:
            iconPadL = designMetric("commandIconPaddingLeft", widget=self, default=11)
            gap = designMetric("commandIconTextGap", widget=self, default=6)
            y = (self.height() - ih) / 2
            super()._drawIcon(self._icon, painter, QRectF(iconPadL, y, iw, ih))

            textX = iconPadL + iw + gap
            availW = max(0, self.width() - textX - 4)
            label = fm.elidedText(self.text(), Qt.ElideRight, availW)
            rect = QRectF(textX, 0, availW, self.height())
            painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, label)
        elif style == Qt.ToolButtonTextUnderIcon:
            x = (self.width() - iw) / 2
            topPad = max(4, (self.height() - ih - fm.height() - 4) / 2)
            super()._drawIcon(self._icon, painter, QRectF(x, topPad, iw, ih))

            availW = max(0, self.width() - 4)
            label = fm.elidedText(self.text(), Qt.ElideRight, availW)
            rect = QRectF(2, topPad + ih + 3, availW, max(0, self.height() - topPad - ih - 3))
            painter.drawText(rect, Qt.AlignHCenter | Qt.AlignTop, label)

        self._drawFocusRect(painter)


class CommandToolTipFilter(ToolTipFilter):
    """ Command tool tip filter """

    def _canShowToolTip(self) -> bool:
        return super()._canShowToolTip() and self.parent().isIconOnly()


class MoreActionsButton(CommandButton):
    """ More action button """

    def _postInit(self):
        super()._postInit()
        self.setIcon(FluentIcon.MORE)
        self.setAccessibleName(self.tr("More actions"))
        self.setToolTip(self.tr("More actions"))

    def sizeHint(self):
        h = designMetric("commandButtonHeight", widget=self, default=34)
        w = max(32, designMetric("commandIconOnlyWidth", widget=self, default=48) - 8)
        return QSize(w, h)

    def clearState(self):
        self.setAttribute(Qt.WA_UnderMouse, False)
        e = QHoverEvent(QEvent.HoverLeave, QPoint(-1, -1), QPoint())
        QApplication.sendEvent(self, e)


class CommandSeparator(QWidget):
    """ Command separator """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._orientation = Qt.Horizontal
        self._updateSize()
        designTokens.subscribe(self, self._onDesignTokensChanged)

    def _onDesignTokensChanged(self):
        self._updateSize()
        self.update()

    def setOrientation(self, orientation: Qt.Orientation):
        """ Set separator orientation """
        if self._orientation == orientation:
            return
        
        self._orientation = orientation
        self._updateSize()
        self.update()

    def orientation(self):
        """ Get separator orientation """
        return self._orientation

    def _updateSize(self):
        """ Update size based on orientation and density tokens """
        thick = designMetric("commandSeparatorSize", widget=self, default=9)
        length = designMetric("commandButtonHeight", widget=self, default=34)
        if self._orientation == Qt.Horizontal:
            self.setFixedSize(thick, length)
        else:
            self.setFixedSize(length, thick)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setPen(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        
        if self._orientation == Qt.Horizontal:
            x = self.width() // 2
            painter.drawLine(x, 2, x, self.height() - 2)
        else:
            y = self.height() // 2
            painter.drawLine(2, y, self.width() - 2, y)


class CommandMenuItemDelegate(ShortcutMenuItemDelegate):
    """Shortcut delegate that also draws checkmarks when a menu contains checkable actions."""

    def paint(self, painter: QPainter, option, index):
        super().paint(painter, option, index)
        if self._isSeparator(index):
            return
        action = index.data(Qt.UserRole)
        if not (isinstance(action, QAction) and isQtValid(action) and action.isCheckable() and action.isChecked()):
            return
        painter.save()
        painter.setRenderHints(QPainter.Antialiasing)
        if not (option.state & QStyle.State_MouseOver):
            painter.setOpacity(0.8)
        s = 11
        x = option.rect.x() + 10
        y = option.rect.center().y() - s / 2
        FluentIcon.ACCEPT.render(painter, QRectF(x, y, s, s))
        painter.restore()


class CommandMenu(RoundMenu):
    """ Command menu """

    def __init__(self, parent=None):
        super().__init__("", parent)
        self.view.setItemDelegate(CommandMenuItemDelegate(self.view))
        self._applyDesignTokens()
        designTokens.subscribe(self, self._applyDesignTokens)

    def _hasCheckableAction(self) -> bool:
        return any(isQtValid(a) and a.isCheckable() for a in self._actions)

    def _adjustItemText(self, item, action: QAction):
        w = super()._adjustItemText(item, action)
        if self._hasCheckableAction():
            item.setText("  " + item.text())
            item.setSizeHint(QSize(w + 22, self.itemHeight))
            return w + 22
        return w

    def _applyDesignTokens(self):
        itemH = designMetric("commandItemHeight", widget=self, default=32)
        iconSz = designMetric("commandIconSize", widget=self, default=16)
        fontSize = designMetric("commandFontSize", widget=self, default=12)
        self.setItemHeight(itemH)
        self.view.setIconSize(QSize(iconSz, iconSz))
        self.view.setFont(getFont(fontSize))

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        useAni = ani and not widgetReducedMotion(self) and motionDuration(MotionToken.MENU, widget=self) > 0
        if not useAni:
            aniType = MenuAnimationType.NONE
        return super().exec(pos, useAni, aniType)


class CommandBar(QFrame):
    """ Command bar """

    def __init__(self, parent=None):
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
        super().changeEvent(e)
        if e.type() == QEvent.ParentChange:
            if hasattr(self, '_text') or hasattr(self, 'moreButton'):
                self._applyDesignTokens()

    def _applyDesignTokens(self):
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
        return self._actionMeta.get(id(action), {"priority": 0, "pinned": False, "group": ""})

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
        cleaned: List[QWidget] = []
        for w in widgets:
            if isinstance(w, CommandSeparator):
                if not cleaned or isinstance(cleaned[-1], CommandSeparator):
                    continue
                cleaned.append(w)
            else:
                cleaned.append(w)
        while cleaned and isinstance(cleaned[-1], CommandSeparator):
            cleaned.pop()
        return cleaned

    def _hasSeparatorBetween(self, all_widgets: List[QWidget], prev_idx: int, cur_idx: int) -> bool:
        for i in range(prev_idx + 1, cur_idx):
            if isinstance(all_widgets[i], CommandSeparator):
                return True
        return False

    def _styleForButtonInAdaptiveMode(self, button: CommandButton, base_style: Qt.ToolButtonStyle) -> Qt.ToolButtonStyle:
        if base_style == Qt.ToolButtonIconOnly:
            act = button.action()
            has_icon = act is not None and not act.icon().isNull()
            if not has_icon and button.text():
                return Qt.ToolButtonTextOnly
        return base_style

    def _updateAdaptiveStyle(self, layout_widgets: List[QWidget]):
        """Switch button display style between text+icon (wide/medium) and icon-only (narrow).

        Buttons whose QAction has no icon fall back to TextOnly in narrow mode so they never render blank.
        """
        if not self._adaptiveDisplayMode or self._orientation != Qt.Horizontal:
            target_style = self._toolButtonStyle
        else:
            avail_w = self.width()
            compact_w = self._adaptiveCompactWidth
            if avail_w <= compact_w:
                target_style = Qt.ToolButtonIconOnly
            else:
                target_style = (
                    self._toolButtonStyle
                    if self._toolButtonStyle not in (Qt.ToolButtonIconOnly, Qt.ToolButtonFollowStyle)
                    else Qt.ToolButtonTextBesideIcon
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
        meta = self._actionMeta.setdefault(id(action), {"priority": 0, "pinned": False, "group": ""})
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
        meta = self._actionMeta.setdefault(id(action), {"priority": 0, "pinned": False, "group": ""})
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
        meta = self._actionMeta.setdefault(id(action), {"priority": 0, "pinned": False, "group": ""})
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
        meta = self._actionMeta.setdefault(id(action), {"priority": 0, "pinned": False, "group": ""})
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

        idx = ordered.index(currentBtn)
        prev_key = Qt.Key_Left if self._orientation == Qt.Horizontal else Qt.Key_Up
        next_key = Qt.Key_Right if self._orientation == Qt.Horizontal else Qt.Key_Down

        if key == prev_key:
            target = ordered[(idx - 1) % len(ordered)]
        elif key == next_key:
            target = ordered[(idx + 1) % len(ordered)]
        elif key == Qt.Key_Home:
            target = ordered[0]
        elif key == Qt.Key_End:
            target = ordered[-1]
        else:
            return False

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
                # 竖直拖动区域高度转为水平时不需要考虑
                height = max(w.height() for w in self._widgets)
                # 如果有拖动区域，确保高度足够容纳拖动区域
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                    height = max(height, self._dragHandleRect.height())
                self.setFixedHeight(height)
                self.setMaximumWidth(16777215)  # Reset width constraint
            else:
                # 水平拖动区域宽度转为竖直时不需要考虑  
                width = max(w.width() for w in self._widgets)
                # 如果有拖动区域，确保宽度足够容纳拖动区域
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                    width = max(width, self._dragHandleRect.width())
                self.setFixedWidth(width)
                self.setMaximumHeight(16777215)  # Reset height constraint
        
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
        self.setSpacing(spacing)

    def spacing(self):
        return self._spacing

    def addAction(self, action: QAction, *, priority: int = 0, pinned: bool = False, group: str = ""):
        """ add action

        Parameters
        ----------
        action: QAction
            the action to add
        priority: int
            overflow retention priority (higher stays visible longer)
        pinned: bool
            pinned actions stay visible before unpinned actions
        group: str
            optional logical group name
        """
        if action is None or not isQtValid(action):
            return None
        if action in self.actions():
            if priority != 0 or pinned or group:
                self.setActionMetadata(action, priority=priority, pinned=pinned, group=group)
            return None

        self._actionMeta[id(action)] = {
            "priority": int(priority),
            "pinned": bool(pinned),
            "group": str(group or ""),
        }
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

        self._actionMeta[id(action)] = {
            "priority": int(priority),
            "pinned": bool(pinned),
            "group": str(group or ""),
        }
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

        # Set fixed size based on orientation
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
            # Horizontal layout - 考虑拖动区域偏移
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
            # Vertical layout - 考虑拖动区域偏移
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
        chosen_sorted = sorted(selected_indices)
        result: List[QWidget] = []
        prev_idx: Optional[int] = None
        for idx in chosen_sorted:
            if prev_idx is not None and self._hasSeparatorBetween(layout_widgets, prev_idx, idx):
                for s_idx in range(prev_idx + 1, idx):
                    if isinstance(layout_widgets[s_idx], CommandSeparator):
                        result.append(layout_widgets[s_idx])
                        break
            result.append(layout_widgets[idx])
            prev_idx = idx
        return self._cleanSeparators(result)

    def _visibleWidgets(self) -> List[QWidget]:
        """ return the visible widgets in layout """
        layout_widgets = self._layoutWidgets()
        cleaned_all = self._cleanSeparators(layout_widgets)
        avail = self.width() if self._orientation == Qt.Horizontal else self.height()
        has_hidden_actions = bool(self._visibleHiddenActions())

        if self._measureWidgetsSpan(cleaned_all, has_hidden_actions) <= avail:
            return cleaned_all

        if not self._shouldUsePriorityOverflow(layout_widgets):
            margins = self.contentsMargins()
            if self._orientation == Qt.Horizontal:
                base = margins.left() + margins.right() + self.moreButton.width()
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.width() > 8:
                    base += self._dragHandleRect.width()
            else:
                base = margins.top() + margins.bottom() + self.moreButton.height()
                if hasattr(self, '_dragHandleRect') and self._dragHandleRect.height() > 8:
                    base += self._dragHandleRect.height()

            selected: List[QWidget] = []
            used = base
            for widget in cleaned_all:
                step = (widget.width() if self._orientation == Qt.Horizontal else widget.height()) + self.spacing()
                if used + step > avail:
                    break
                selected.append(widget)
                used += step
            return self._cleanSeparators(selected)

        # Priority + pinned overflow preserving original declaration order and clean separators.
        item_indices = [i for i, w in enumerate(layout_widgets) if not isinstance(w, CommandSeparator)]

        def _retention_key(idx: int):
            w = layout_widgets[idx]
            if isinstance(w, CommandButton):
                act = w.action()
                if act is not None:
                    meta = self._metaForAction(act)
                    return (0 if meta.get("pinned") else 1, -int(meta.get("priority", 0)), idx)
            return (1, 0, idx)

        ordered_by_priority = sorted(item_indices, key=_retention_key)
        selected_indices: Set[int] = set()
        for idx in ordered_by_priority:
            trial = selected_indices | {idx}
            trial_seq = self._buildStableSequence(layout_widgets, trial)
            need_more = has_hidden_actions or len(trial) < len(item_indices)
            if self._measureWidgetsSpan(trial_seq, need_more) <= avail:
                selected_indices = trial

        return self._buildStableSequence(layout_widgets, selected_indices)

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

        # Strip leading/trailing/consecutive separator markers
        cleaned: List[object] = []
        for item in entries:
            if item is None:
                if not cleaned or cleaned[-1] is None:
                    continue
                cleaned.append(None)
            else:
                cleaned.append(item)
        while cleaned and cleaned[-1] is None:
            cleaned.pop()
        return cleaned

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
        more_ref = weakref.ref(self.moreButton)

        def _onClosed():
            btn = more_ref()
            if btn is not None and isQtValid(btn) and btn.isVisible() and btn.isEnabled():
                cur = QApplication.focusWidget()
                if cur is None:
                    btn.setFocus(Qt.OtherFocusReason)
            if isQtValid(menu):
                menu.deleteLater()

        menu.closedSignal.connect(_onClosed)

        if self._orientation == Qt.Horizontal:
            x = -menu.width() + menu.layout().contentsMargins().right() + \
                self.moreButton.width() + 18
            if self._menuAnimation == MenuAnimationType.DROP_DOWN:
                y = self.moreButton.height()
            else:
                y = -5
        else:
            # Vertical orientation - show menu to the right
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

        # adjust the shape of view
        view = self.parent()  # type: CommandBarView
        view.setMenuVisible(True)

        # adjust the shape of menu
        def _onClosed():
            if isQtValid(view):
                view.setMenuVisible(False)
            if isQtValid(menu):
                menu.deleteLater()

        menu.closedSignal.connect(_onClosed)
        menu.setDropDown(self.isMenuDropDown(), menu.view.width() > view.width()+5)

        # adjust menu size
        if menu.view.width() < view.width():
            menu.view.setFixedWidth(view.width())
            menu.adjustSize()

        x = -menu.width() + menu.layout().contentsMargins().right() + \
            self.moreButton.width() + 18
        if self.isMenuDropDown():
            y = self.moreButton.height()
        else:
            y = -13
            menu.setShadowEffect(0, (0, 0), QColor(0, 0, 0, 0))
            menu.layout().setContentsMargins(12, 20, 12, 8)

        pos = self.moreButton.mapToGlobal(QPoint(x, y))
        useAni = not widgetReducedMotion(self)
        menu.exec(pos, ani=useAni, aniType=self._menuAnimation)


class CommandBarView(FlyoutViewBase):
    """ Command bar view """

    def __init__(self, parent=None):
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


class DockPosition(Enum):
    """ Dock position enumeration """
    TOP = Qt.TopDockWidgetArea
    BOTTOM = Qt.BottomDockWidgetArea
    LEFT = Qt.LeftDockWidgetArea
    RIGHT = Qt.RightDockWidgetArea


class VerticalCommandBar(CommandBar):
    """ Vertical command bar """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOrientation(Qt.Vertical)


class ResponsiveCommandBar(CommandBar):
    """ Responsive command bar """

    def __init__(self, parent=None):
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

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dockPosition = DockPosition.TOP
        self._dragStartPos = QPoint()
        self._isDragging = False
        self._dragHandleRect = QRect()
        self._isResponsive = True
        self._isFloating = False  # 新增：是否为自由浮动状态
        self._pendingOrientation = None  # 新增：待切换的方向
        
        self.setMouseTracking(True)
        self._updateDragHandle()
        
        # 确保初始时有正确的最小尺寸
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
        
        # 先切换方向，再设置停靠位置
        if position in [DockPosition.LEFT, DockPosition.RIGHT]:
            self._pendingOrientation = Qt.Vertical
        else:
            self._pendingOrientation = Qt.Horizontal
        
        # 应用方向切换
        if self._pendingOrientation != oldOrientation:
            self.setOrientation(self._pendingOrientation)
            # 强制更新几何布局
            self.updateGeometry()
        
        self._dockPosition = position
        self._isFloating = False
        self._updateDragHandle()
        
        # 根据停靠位置调整尺寸
        if position in [DockPosition.LEFT, DockPosition.RIGHT]:
            # 竖直停靠时，调整高度
            self.resizeToSuitableHeight()
            # 重置宽度约束
            self.setMaximumWidth(16777215)
        else:
            # 水平停靠时，调整宽度
            self.resizeToSuitableWidth()
            # 重置高度约束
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
            # 水平时，在左侧增加拖动区域
            self._dragHandleRect = QRect(0, 0, handleSize, self.height())
        else:
            # 竖直时，在上方增加拖动区域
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
            # Update cursor
            self.setCursor(Qt.ClosedHandCursor)
            
            # Move the command bar
            newPos = event.globalPos() - self._dragStartPos
            self.move(newPos)
            
            # Detect dock position based on position relative to parent
            if self.parent():
                parentRect = self.parent().rect()
                localPos = self.parent().mapFromGlobal(event.globalPos())
                
                # 增加停靠阈值，更容易触发停靠
                dockThreshold = 80
                
                # Determine which edge is closest
                distances = {
                    DockPosition.TOP: localPos.y(),
                    DockPosition.BOTTOM: parentRect.height() - localPos.y(),
                    DockPosition.LEFT: localPos.x(),
                    DockPosition.RIGHT: parentRect.width() - localPos.x()
                }
                
                # Find closest edge
                closest = min(distances.items(), key=lambda x: x[1])
                if closest[1] < dockThreshold:
                    # 预览停靠位置，但不立即切换
                    self._pendingDockPosition = closest[0]
                else:
                    # 远离边缘时设为浮动状态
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
            
            # 检查是否需要停靠
            if hasattr(self, '_pendingDockPosition') and self._pendingDockPosition:
                # 执行停靠
                self.setDockPosition(self._pendingDockPosition)
                
                # Snap to final position based on dock position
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
                
                # 停靠后再次强制更新布局
                self.updateGeometry()
            else:
                # 自由浮动状态
                self._isFloating = True
            
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, e):
        """ Paint with drag handle indicator - Fluent 2 设计风格 """
        super().paintEvent(e)
        
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        
        # Fluent 2 设计风格的拖动区域
        handleSize = self._dragHandleSize()
        bgColor = semanticColor(SemanticColor.BG_HOVER, widget=self)
        borderColor = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        dotColor = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        if self.orientation() == Qt.Horizontal:
            # 水平布局 - 左侧拖动区域
            handleRect = QRect(2, 4, handleSize - 4, self.height() - 8)
            
            # 绘制背景
            painter.fillRect(handleRect, bgColor)
            
            # 绘制边框（仅在悬停或拖动时）
            if self._isDragging or self._dragHandleRect.contains(self.mapFromGlobal(self.cursor().pos())):
                painter.setPen(QPen(borderColor, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(handleRect, 3, 3)
            
            # 绘制 Fluent 2 风格的拖动点（三行两列）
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
            # 竖直布局 - 上方拖动区域
            handleRect = QRect(4, 2, self.width() - 8, handleSize - 4)
            
            # 绘制背景
            painter.fillRect(handleRect, bgColor)
            
            # 绘制边框（仅在悬停或拖动时）
            if self._isDragging or self._dragHandleRect.contains(self.mapFromGlobal(self.cursor().pos())):
                painter.setPen(QPen(borderColor, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(handleRect, 3, 3)
            
            # 绘制 Fluent 2 风格的拖动点（三列两行）
            painter.setPen(QPen(dotColor, 2, Qt.SolidLine, Qt.RoundCap))
            
            dotSpacing = max(4, handleSize // 3)
            dotX = self.width() // 2 - dotSpacing
            cy = handleSize // 2
            yOffset = max(2, handleSize // 6)
            
            for col in range(3):
                x = dotX + col * dotSpacing
                painter.drawPoint(x, cy - yOffset)
                painter.drawPoint(x, cy + yOffset)
        
        # 如果正在拖动且接近停靠边缘，显示预览
        if self._isDragging and hasattr(self, '_pendingDockPosition') and self._pendingDockPosition:
            # 注释掉在父容器绘制预览的功能，避免绘制警告
            # 这种预览应该通过其他方式实现，比如父容件的paintEvent
            pass


def _disconnectBarActionWatchers(slots: Dict[int, Tuple[weakref.ref, object]]):
    for _aid, (act_ref, slot) in list(slots.items()):
        act = act_ref()
        if act is not None and isQtValid(act):
            try:
                act.destroyed.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
    slots.clear()
