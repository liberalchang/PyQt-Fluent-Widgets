# coding:utf-8
"""Child widgets, separators, delegates, and menus for CommandBar (M12.3)."""
from enum import Enum
import weakref

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QFont, QHoverEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QStyle, QWidget

from ....common.design_tokens import (
    MotionToken,
    SemanticColor,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
    widgetReducedMotion,
)
from ....common.font import getFont
from ....common.icon import FluentIcon
from .._m3_utils import isQtValid
from ..button import TransparentToggleToolButton
from ..command_manager import formatActionToolTip
from ..menu import MenuAnimationType, RoundMenu, ShortcutMenuItemDelegate
from ..tool_tip import ToolTipFilter
from .binding import bindButtonToAction, unbindActionConnections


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
        conns = self._actionConnections
        self.destroyed.connect(lambda _obj=None, c=conns: unbindActionConnections(c))

    def _setCommandBar(self, bar):
        self._commandBarRef = weakref.ref(bar) if bar is not None else None

    def _commandBar(self):
        return self._commandBarRef() if self._commandBarRef is not None else None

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
        # Mutate in place so the destroyed cleanup hook always sees active connections.
        self._actionConnections[:] = bindButtonToAction(self, action)

        if not getattr(self, '_toolTipFilterInstalled', False):
            self.installEventFilter(CommandToolTipFilter(self, 700))
            self._toolTipFilterInstalled = True

    def detachAction(self):
        """Disconnect current action signals so removed buttons cannot fire or be updated."""
        self._action = None
        unbindActionConnections(self._actionConnections)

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
        if not isQtValid(self):
            return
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
        if not isQtValid(self):
            return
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


class DockPosition(Enum):
    """ Dock position enumeration """
    TOP = Qt.TopDockWidgetArea
    BOTTOM = Qt.BottomDockWidgetArea
    LEFT = Qt.LeftDockWidgetArea
    RIGHT = Qt.RightDockWidgetArea
