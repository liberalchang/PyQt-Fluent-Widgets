# coding:utf-8
from typing import Optional, Union
import sys

from PySide6.QtCore import Qt, QSize, QRect, QRectF, QEvent
from PySide6.QtGui import QIcon, QPainter, QColor, QRegion
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QApplication, QGraphicsOpacityEffect

from ..common.config import qconfig, WindowEffect
from ..common.design_tokens import MaterialMode, SemanticColor, semanticColor
from ..common.icon import FluentIconBase, FluentIcon, toQIcon, drawIcon
from ..common.router import qrouter
from ..common.style_sheet import FluentStyleSheet, isDarkTheme
from ..common.animation import BackgroundAnimationWidget
from ..components.widgets.frameless_window import FramelessWindow
from ..components.widgets.label import CaptionLabel
from ..components.navigation import (NavigationInterface, NavigationBar, NavigationItemPosition,
                                     NavigationBarPushButton, NavigationTreeWidget, NavigationDisplayMode)
from .material_controller import controller_for
from .platform.frameless import TitleBar, TitleBarBase, TitleBarButton, is_offscreen_platform
from .stacked_widget import StackedWidget


class FluentWidget(BackgroundAnimationWidget, FramelessWindow):
    """ Fluent widget """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        self._isMicaEnabled = False
        self._isAcrylicEnabled = False
        self._acrylicOpacity = 0.5
        self._windowEffectFixWidget = None
        self._materialController = None
        self._lightBackgroundColor = QColor(240, 244, 249)
        self._darkBackgroundColor = QColor(32, 32, 32)
        self._titleLabelBgColor = None
        self._titleLabelTextColor = None
        super().__init__(parent=parent)

        # show system title bar buttons on macOS
        if sys.platform == "darwin":
            self.setSystemTitleBarButtonVisible(True)

        # set up title bar
        self.setTitleBar(FluentWidgetTitleBar(self))

        # Attach unified per-window material controller (inherits global/legacy preference
        # unless an explicit per-window override is requested).
        self._materialController = controller_for(self)
        self._materialController.resultChanged.connect(self._onMaterialResultChanged)
        self._syncMaterialVisualState(self._materialController.result)

        qconfig.themeChangedFinished.connect(self._onThemeChangedFinished)

        # Legacy hook kept as a safe no-op by default (no implicit hidden OpenGL widget,
        # no delayed force-enable timer, and no 1px resize workaround).
        self._setupWindowEffectFix()

    def materialController(self):
        """Return the unified WindowMaterialController bound to this window."""
        return self._materialController

    def materialResult(self):
        """Return the latest WindowMaterialApplyResult for this window."""
        return self._materialController.result

    def setMaterialMode(self, mode):
        """Set an explicit window material request (or None to inherit global/legacy config)."""
        return self._materialController.set_request(mode)

    def _syncMaterialVisualState(self, result):
        native_mica = bool(
            result.appliedToWindow
            and result.apiAccepted
            and result.effective in (MaterialMode.MICA, MaterialMode.MICA_ALT)
        )
        native_acrylic = bool(
            result.appliedToWindow
            and result.apiAccepted
            and result.effective == MaterialMode.ACRYLIC
        )
        self._isMicaEnabled = native_mica
        self._isAcrylicEnabled = native_acrylic
        self.setBackgroundColor(self._normalBackgroundColor())

    def _onMaterialResultChanged(self, result):
        self._syncMaterialVisualState(result)
        self.update()

    def setCustomBackgroundColor(self, light, dark):
        """ set custom background color

        Parameters
        ----------
        light, dark: QColor | Qt.GlobalColor | str
            background color in light/dark theme mode
        """
        self._lightBackgroundColor = QColor(light)
        self._darkBackgroundColor = QColor(dark)
        self.setBackgroundColor(self._normalBackgroundColor())

    def setWindowEffect(self, effect: WindowEffect):
        """ set window effect """
        if effect == WindowEffect.MICA:
            self._materialController.set_request(MaterialMode.MICA)
        elif effect == WindowEffect.ACRYLIC:
            self._materialController.set_request(MaterialMode.ACRYLIC)
        else:
            self._materialController.set_request(MaterialMode.SOLID)

    def _normalBackgroundColor(self):
        ctrl = getattr(self, "_materialController", None)
        if ctrl is None:
            return self._darkBackgroundColor if isDarkTheme() else self._lightBackgroundColor

        res = ctrl.result
        if res.appliedToWindow and res.apiAccepted and res.effective in (
            MaterialMode.MICA,
            MaterialMode.MICA_ALT,
            MaterialMode.ACRYLIC,
        ):
            return QColor(0, 0, 0, 0)

        if res.effective == MaterialMode.HIGH_CONTRAST:
            return semanticColor(SemanticColor.BG_BASE, widget=self)

        return self._darkBackgroundColor if isDarkTheme() else self._lightBackgroundColor

    def _onThemeChangedFinished(self):
        self._materialController.refresh()
        # A pending themeChanged animation would repaint the previous theme
        # on its next tick, after the final background has already been set.
        self.backgroundColorAni.stop()
        self.setBackgroundColor(self._normalBackgroundColor())

    def paintEvent(self, e):
        super().paintEvent(e)

        res = self._materialController.result
        if res.appliedToWindow and res.apiAccepted and res.effective in (
            MaterialMode.MICA,
            MaterialMode.MICA_ALT,
            MaterialMode.ACRYLIC,
        ):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        else:
            painter = QPainter(self)
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.backgroundColor)
            painter.drawRect(self.rect())

    def showEvent(self, e):
        super().showEvent(e)
        self.setRoundedCornersEnabled(True)

    def setMicaEffectEnabled(self, isEnabled: bool, isAlt: bool = False):
        """ set whether the mica effect is enabled, delegated to WindowMaterialController """
        if isEnabled:
            self._materialController.set_request(
                MaterialMode.MICA_ALT if isAlt else MaterialMode.MICA
            )
            return

        # Revoke only when current requested/effective mode is Mica / Mica Alt
        res = self._materialController.result
        cur_req = self._materialController.request
        if (
            res.effective in (MaterialMode.MICA, MaterialMode.MICA_ALT)
            or res.requested in (MaterialMode.MICA, MaterialMode.MICA_ALT, MaterialMode.AUTO)
            or cur_req in (MaterialMode.MICA, MaterialMode.MICA_ALT)
        ):
            self._materialController.set_request(MaterialMode.SOLID)

    def setAcrylicEffectEnabled(self, isEnabled: bool):
        """ set whether the acrylic effect is enabled, delegated to WindowMaterialController """
        if isEnabled:
            self._materialController.set_request(MaterialMode.ACRYLIC)
            return

        # Revoke only when current requested/effective mode is Acrylic
        res = self._materialController.result
        cur_req = self._materialController.request
        if res.effective == MaterialMode.ACRYLIC or res.requested == MaterialMode.ACRYLIC or cur_req == MaterialMode.ACRYLIC:
            self._materialController.set_request(MaterialMode.SOLID)

    def setAcrylicOpacity(self, opacity: float):
        """ set the opacity of acrylic effect

        Parameters
        ----------
        opacity: float
            opacity value, range from 0 to 1
        """
        if not 0 <= opacity <= 1:
            return

        self._acrylicOpacity = float(opacity)
        self._materialController.set_acrylic_opacity(self._acrylicOpacity)

    def isMicaEffectEnabled(self):
        res = self._materialController.result
        return bool(
            res.appliedToWindow
            and res.apiAccepted
            and res.effective in (MaterialMode.MICA, MaterialMode.MICA_ALT)
        )

    def isAcrylicEffectEnabled(self):
        res = self._materialController.result
        return bool(
            res.appliedToWindow
            and res.apiAccepted
            and res.effective == MaterialMode.ACRYLIC
        )

    def _setupWindowEffectFix(self):
        """Disabled by default: no implicit hidden QOpenGLWidget is created."""
        self._windowEffectFixWidget = None

    def _updateTitleLabelStyle(self):
        """ compose and apply title label style sheet from stored properties """
        if not hasattr(self, 'titleBar') or not hasattr(self.titleBar, 'titleLabel'):
            return

        rules = []
        if self._titleLabelBgColor is not None:
            rules.append(
                f"background-color: {self._titleLabelBgColor.name(QColor.HexArgb)}; "
                f"padding: 0 4px; border-radius: 4px;"
            )
        if self._titleLabelTextColor is not None:
            rules.append(f"color: {self._titleLabelTextColor.name(QColor.HexArgb)};")

        self.titleBar.titleLabel.setStyleSheet(" ".join(rules))

    def setWindowTitleBarColor(self, color: Union[QColor, str]):
        """ set title label background color """
        self._titleLabelBgColor = QColor(color) if color is not None else None
        self._updateTitleLabelStyle()

    # def setTitleBarBackgroundColor(self, color: Union[QColor, str]):
    #     """ set title bar background color """
    #     c = QColor(color)
    #     self.titleBar.setStyleSheet(f"background-color: {c.name(QColor.HexArgb)}")

    def setWindowTitleColor(self, color: Union[QColor, str]):
        """ set title text color """
        self._titleLabelTextColor = QColor(color) if color is not None else None
        self._updateTitleLabelStyle()

    def setWindowBorderColor(self, color: Union[QColor, str]):
        """ set window border color """
        if sys.platform != 'win32' or sys.getwindowsversion().build < 22000 or is_offscreen_platform():
            return

        from ctypes import c_int, byref, sizeof
        import ctypes

        c = QColor(color)
        # DWM expects 0x00BBGGRR
        color_value = (c.blue() << 16) | (c.green() << 8) | c.red()

        DWMWA_BORDER_COLOR = 34
        dwAttribute = DWMWA_BORDER_COLOR
        pvAttribute = c_int(color_value)
        cbAttribute = sizeof(pvAttribute)

        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            int(self.winId()), dwAttribute, byref(pvAttribute), cbAttribute
        )

    def setWindowCornerPreference(self, preference: str = "round"):
        if sys.platform != 'win32' or sys.getwindowsversion().build < 22000 or is_offscreen_platform():
            return

        from ctypes import c_int, byref, sizeof
        import ctypes

        mapping = {
            "default": 0,
            "donotround": 1,
            "round": 2,
            "roundsmall": 3
        }
        value = mapping.get(preference.lower(), 2)

        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        dwAttribute = DWMWA_WINDOW_CORNER_PREFERENCE
        pvAttribute = c_int(value)
        cbAttribute = sizeof(pvAttribute)

        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            int(self.winId()), dwAttribute, byref(pvAttribute), cbAttribute
        )

    def setRoundedCornersEnabled(self, isEnabled: bool = True):
        self.setWindowCornerPreference("round" if isEnabled else "donotround")

    def setWidgetOpacity(self, widget: QWidget, opacity: float):
        """ set opacity of any widget """
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(opacity)
        widget.setGraphicsEffect(effect)

    def systemTitleBarRect(self, size: QSize) -> QRect:
        """ Returns the system title bar rect, only works for macOS

        Parameters
        ----------
        size: QSize
            original system title bar rect
        """
        return QRect(0, 0 if self.isFullScreen() else 2, 75, size.height())

    def setTitleBar(self, titleBar):
        super().setTitleBar(titleBar)

        # hide title bar buttons on macOS
        if sys.platform == "darwin" and self.isSystemButtonVisible() and isinstance(titleBar, TitleBarBase):
            titleBar.minBtn.hide()
            titleBar.maxBtn.hide()
            titleBar.closeBtn.hide()

        self._updateTitleLabelStyle()


class FluentWindowBase(FluentWidget):
    """ Fluent window base class """

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.hBoxLayout = QHBoxLayout(self)
        self.stackedWidget = StackedWidget(self)
        self.navigationInterface = None

        # initialize layout
        self.hBoxLayout.setSpacing(0)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)

        FluentStyleSheet.FLUENT_WINDOW.apply(self.stackedWidget)

    def addSubInterface(self, interface: QWidget, icon: Union[FluentIconBase, QIcon, str], text: str,
                        position=NavigationItemPosition.TOP):
        """ add sub interface """
        raise NotImplementedError

    def removeInterface(self, interface: QWidget, isDelete=False):
        """ remove sub interface

        Parameters
        ----------
        interface: QWidget
            sub interface to be removed

        isDelete: bool
            whether to delete the sub interface
        """
        raise NotImplementedError

    def switchTo(self, interface: QWidget):
        self.stackedWidget.setCurrentWidget(interface, popOut=False)

    def _onCurrentInterfaceChanged(self, index: int):
        widget = self.stackedWidget.widget(index)
        self.navigationInterface.setCurrentItem(widget.objectName())
        qrouter.push(self.stackedWidget, widget.objectName())

        self._updateStackedBackground()

    def _updateStackedBackground(self):
        isTransparent = self.stackedWidget.currentWidget().property("isStackedTransparent")
        if bool(self.stackedWidget.property("isTransparent")) == isTransparent:
            return

        self.stackedWidget.setProperty("isTransparent", isTransparent)
        self.stackedWidget.setStyle(QApplication.style())

    def systemTitleBarRect(self, size: QSize) -> QRect:
        """ Returns the system title bar rect, only works for macOS

        Parameters
        ----------
        size: QSize
            original system title bar rect
        """
        return QRect(size.width() - 75, 0 if self.isFullScreen() else 8, 75, size.height())


class FluentTitleBarButton(TitleBarButton):
    """ Fluent title bar button """

    def __init__(self, icon: Union[str, QIcon, FluentIconBase], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setIcon(icon)

    def setIcon(self, icon: Union[str, QIcon, FluentIconBase]):
        self._icon = icon
        self.update()

    def icon(self) -> QIcon:
        return toQIcon(self._icon)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing |
                               QPainter.SmoothPixmapTransform)
        _, bgColor = self._getColors()

        # draw background
        painter.setBrush(bgColor)
        painter.setPen(Qt.NoPen)
        painter.drawRect(self.rect())

        # draw icon
        iw, ih = self.iconSize().width(), self.iconSize().height()
        x = (self.width() - iw) / 2
        y = (self.height() - ih) / 2
        drawIcon(self._icon, painter, QRectF(x, y, iw, ih))



class FluentTitleBar(TitleBar):
    """ Fluent title bar"""

    def __init__(self, parent: Optional[QWidget]) -> None:
        super().__init__(parent)
        self.setFixedHeight(48)
        self.hBoxLayout.removeWidget(self.minBtn)
        self.hBoxLayout.removeWidget(self.maxBtn)
        self.hBoxLayout.removeWidget(self.closeBtn)

        # 返回按钮隐藏时，为标题栏左侧增加间距，避免窗口图标贴边
        self._leftMarginWhenReturnHidden = 12

        self.returnButton = FluentTitleBarButton(FluentIcon.RETURN, self)
        self.returnButton.setFixedSize(46, 48)
        self.returnButton.clicked.connect(self._onReturnButtonClicked)
        self.hBoxLayout.insertWidget(0, self.returnButton, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.returnButton.hide()

        # add window icon
        self.iconLabel = QLabel(self)
        self.iconLabel.setFixedSize(18, 18)
        self.hBoxLayout.insertWidget(1, self.iconLabel, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.window().windowIconChanged.connect(self.setIcon)

        # add title label
        self.titleLabel = CaptionLabel(self)
        self.hBoxLayout.insertWidget(2, self.titleLabel, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.titleLabel.setObjectName('titleLabel')
        self.window().windowTitleChanged.connect(self.setTitle)

        # menu bar placeholder (inserted at index 2)
        self._menuBar = None

        self.vBoxLayout = QVBoxLayout()
        self.buttonLayout = QHBoxLayout()
        # 修复布局边距导致按钮被隐藏的问题
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.buttonLayout.setSpacing(0)
        self.buttonLayout.setContentsMargins(0, 0, 0, 0)
        self.buttonLayout.setAlignment(Qt.AlignTop)
        self.buttonLayout.addWidget(self.minBtn)
        self.buttonLayout.addWidget(self.maxBtn)
        self.buttonLayout.addWidget(self.closeBtn)
        self.vBoxLayout.addLayout(self.buttonLayout)
        self.vBoxLayout.addStretch(1)
        self.hBoxLayout.addLayout(self.vBoxLayout, 0)

        FluentStyleSheet.FLUENT_WINDOW.apply(self)

    def setMenuBar(self, menuBar):
        """Set menu bar in title bar"""
        # from ..components.widgets.menu_bar import MenuBar
        
        if self._menuBar:
            self.hBoxLayout.removeWidget(self._menuBar)
            self._menuBar.deleteLater()
        
        self._menuBar = menuBar
        if menuBar:
            # Insert menu bar after title label (at index 3)
            self.hBoxLayout.insertWidget(3, menuBar, 1, Qt.AlignLeft | Qt.AlignVCenter)

    def _onReturnButtonClicked(self):
        w = self.window()
        if hasattr(w, 'navigationInterface') and hasattr(w.navigationInterface, 'panel'):
            panel = w.navigationInterface.panel
            if hasattr(panel, 'history'):
                panel.history.pop()

    def setReturnButtonVisible(self, isVisible: bool):
        """设置标题栏返回按钮是否可见"""
        self.returnButton.setVisible(isVisible)

        if isVisible:
            self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        else:
            self.hBoxLayout.setContentsMargins(self._leftMarginWhenReturnHidden, 0, 0, 0)

    def menuBar(self):
        """Get current menu bar"""
        return self._menuBar

    def setTitle(self, title):
        self.titleLabel.setText(title)
        self.titleLabel.adjustSize()

    def setIcon(self, icon):
        self.iconLabel.setPixmap(QIcon(icon).pixmap(18, 18))


class FluentWindow(FluentWindowBase):
    """ Fluent window """

    def __init__(self, parent: Optional[QWidget] = None, showReturnButton: bool = True,
                 autoResizeNavigation: bool = False, autoExpandWidth: bool = False,
                 autoDetectContentMinimumWidth: bool = False) -> None:
        super().__init__(parent)
        self.setTitleBar(FluentTitleBar(self))

        self.navigationInterface = NavigationInterface(self, showReturnButton=False)
        self.titleBar.setReturnButtonVisible(showReturnButton)

        # 同步返回按钮可用状态：历史为空时禁用
        if hasattr(self.navigationInterface, 'panel') and hasattr(self.navigationInterface.panel, 'history'):
            self.titleBar.returnButton.setDisabled(True)
            self.navigationInterface.panel.history.emptyChanged.connect(self.titleBar.returnButton.setDisabled)
        self.widgetLayout = QHBoxLayout()
        self._navigationLayout = QVBoxLayout()
        self._navigationLayout.setContentsMargins(0, 0, 0, 0)
        self._navigationLayout.setSpacing(0)

        # initialize layout
        self._navigationLayout.addWidget(self.navigationInterface)
        self.hBoxLayout.addLayout(self._navigationLayout)
        self.hBoxLayout.addLayout(self.widgetLayout)
        self.hBoxLayout.setStretchFactor(self.widgetLayout, 1)

        self.widgetLayout.addWidget(self.stackedWidget)
        self._autoContentTopInset = self.titleBar.height()
        self.widgetLayout.setContentsMargins(0, self._autoContentTopInset, 0, 0)
        self.titleBar.installEventFilter(self)
        self.stackedWidget.installEventFilter(self)
        self.navigationInterface.installEventFilter(self)
        self.navigationInterface.panel._setHostedTopMargin(0)
        self._syncNavigationTitleBarInset()

        self.navigationInterface.displayModeChanged.connect(self.titleBar.raise_)
        self.titleBar.raise_()

        if autoExpandWidth:
            self.navigationInterface.setAutoExpandWidthEnabled(True)
        if autoDetectContentMinimumWidth:
            self.navigationInterface.setAutoDetectContentMinimumWidthEnabled(True)
        if autoResizeNavigation:
            self.navigationInterface.setAutoResizeEnabled(True)

    def setTitleBar(self, titleBar):
        super().setTitleBar(titleBar)
        # FluentWidget installs the initial title bar before the layouts exist.
        if hasattr(self, "_navigationLayout"):
            titleBar.installEventFilter(self)
            self._syncNavigationTitleBarInset()

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize:
            if obj is self.titleBar and e.size().height() != e.oldSize().height():
                self._syncNavigationTitleBarInset()
            elif obj is self.stackedWidget:
                self._updateContentMask()
        elif e.type() == QEvent.Move and obj is self.navigationInterface:
            self._syncDetachedMenuGeometry()
        return super().eventFilter(obj, e)

    def _syncNavigationTitleBarInset(self):
        inset = self.titleBar.height()
        self._navigationLayout.setContentsMargins(0, inset, 0, 0)
        # Keep explicit page margins and Split's full-height page coordinates.
        margins = self.widgetLayout.contentsMargins()
        if margins.top() == self._autoContentTopInset:
            margins.setTop(inset)
            self.widgetLayout.setContentsMargins(margins)
            self._autoContentTopInset = inset
        self._updateContentMask()

    def _syncDetachedMenuGeometry(self):
        # MENU is reparented to the window. Follow the actual layout position
        # even if the title bar changes height in the middle of an animation.
        nav = self.navigationInterface
        panel = nav.panel
        if panel.parentWidget() is not self:
            return
        panel.move(nav.pos())
        ani = panel.expandAni
        if ani.state() == ani.State.Running:
            start, end = ani.startValue(), ani.endValue()
            for rect in (start, end):
                rect.moveTopLeft(nav.pos())
                rect.setHeight(nav.height())
            ani.setStartValue(start)
            ani.setEndValue(end)

    def _updateContentMask(self):
        # A Split page can paint a fully opaque background of its own. Clip
        # the entire subtree, leaving a mask supplied by the caller untouched.
        stacked = self.stackedWidget
        clip = self.titleBar.height() - self.widgetLayout.contentsMargins().top()
        region = QRegion()
        if clip > 0:
            region = QRegion(stacked.rect().adjusted(0, clip, 0, 0))
        current = stacked.mask()
        last = getattr(self, "_fluentContentMask", None)
        if not current.isEmpty() and (last is None or current != last):
            return
        if current != region:
            stacked.setMask(region)
        self._fluentContentMask = region

    def addSubInterface(self, interface: QWidget, icon: Union[FluentIconBase, QIcon, str], text: str,
                        position=NavigationItemPosition.TOP, parent=None, isTransparent=False) -> NavigationTreeWidget:
        """ add sub interface, the object name of `interface` should be set already
        before calling this method

        Parameters
        ----------
        interface: QWidget
            the subinterface to be added

        icon: FluentIconBase | QIcon | str
            the icon of navigation item

        text: str
            the text of navigation item

        position: NavigationItemPosition
            the position of navigation item

        parent: QWidget | str
            * QWidget: the parent of navigation item
            * str: the parent route key of navigation item

        isTransparent: bool
            whether to use transparent background
        """
        if not interface.objectName():
            raise ValueError("The object name of `interface` can't be empty string.")

        parentRouteKey = parent
        if parent and isinstance(parent, QWidget):
            parentRouteKey = parent.objectName()
            if not parentRouteKey:
                raise ValueError("The object name of `parent` can't be empty string.")

        interface.setProperty("isStackedTransparent", isTransparent)
        self.stackedWidget.addWidget(interface)

        # add navigation item
        routeKey = interface.objectName()
        item = self.navigationInterface.addItem(
            routeKey=routeKey,
            icon=icon,
            text=text,
            onClick=lambda: self.switchTo(interface),
            position=position,
            tooltip=text,
            parentRouteKey=parentRouteKey
        )

        # initialize selected item
        if self.stackedWidget.count() == 1:
            self.stackedWidget.currentChanged.connect(self._onCurrentInterfaceChanged)
            self.navigationInterface.setCurrentItem(routeKey)
            qrouter.setDefaultRouteKey(self.stackedWidget, routeKey)

        self._updateStackedBackground()

        return item

    def removeInterface(self, interface, isDelete=False):
        self.navigationInterface.removeWidget(interface.objectName())
        self.stackedWidget.removeWidget(interface)
        interface.hide()

        if isDelete:
            interface.deleteLater()

    def resizeEvent(self, e):
        super().resizeEvent(e)

    def setMenuBar(self, menuBar):
        """Set menu bar in title bar
        
        Parameters
        ----------
        menuBar: MenuBar
            menu bar to set in the title bar
        """
        self.titleBar.setMenuBar(menuBar)

    def menuBar(self):
        """Get current menu bar
        
        Returns
        -------
        MenuBar
            current menu bar or None if not set
        """
        return self.titleBar.menuBar()


class MSFluentTitleBar(FluentTitleBar):

    def __init__(self, parent: Optional[QWidget]) -> None:
        super().__init__(parent)
        self.hBoxLayout.insertSpacing(0, 20)
        self.hBoxLayout.insertSpacing(2, 2)


class FluentWidgetTitleBar(FluentTitleBar):

    def __init__(self, parent: Optional[QWidget]) -> None:
        super().__init__(parent)

        if sys.platform == "darwin":
            self.iconLabel.hide()
            self.titleLabel.hide()
            self.setFixedHeight(28)
        else:
            self.hBoxLayout.setContentsMargins(16, 0, 0, 0)
            self.setFixedHeight(self.buttonLayout.sizeHint().height())

        for button in self.findChildren(TitleBarButton):
            FluentStyleSheet.FLUENT_WINDOW.apply(button)



class MSFluentWindow(FluentWindowBase):
    """ Fluent window in Microsoft Store style """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setTitleBar(MSFluentTitleBar(self))

        self.navigationInterface = NavigationBar(self)

        # initialize layout
        self.hBoxLayout.setContentsMargins(0, 48, 0, 0)
        self.hBoxLayout.addWidget(self.navigationInterface)
        self.hBoxLayout.addWidget(self.stackedWidget, 1)

        self.titleBar.raise_()
        self.titleBar.setAttribute(Qt.WA_StyledBackground)

    def addSubInterface(self, interface: QWidget, icon: Union[FluentIconBase, QIcon, str], text: str,
                        selectedIcon=None, position=NavigationItemPosition.TOP, isTransparent=False) -> NavigationBarPushButton:
        """ add sub interface, the object name of `interface` should be set already
        before calling this method

        Parameters
        ----------
        interface: QWidget
            the subinterface to be added

        icon: FluentIconBase | QIcon | str
            the icon of navigation item

        text: str
            the text of navigation item

        selectedIcon: str | QIcon | FluentIconBase
            the icon of navigation item in selected state

        position: NavigationItemPosition
            the position of navigation item
        """
        if not interface.objectName():
            raise ValueError("The object name of `interface` can't be empty string.")

        interface.setProperty("isStackedTransparent", isTransparent)
        self.stackedWidget.addWidget(interface)

        # add navigation item
        routeKey = interface.objectName()
        item = self.navigationInterface.addItem(
            routeKey=routeKey,
            icon=icon,
            text=text,
            onClick=lambda: self.switchTo(interface),
            selectedIcon=selectedIcon,
            position=position
        )

        if self.stackedWidget.count() == 1:
            self.stackedWidget.currentChanged.connect(self._onCurrentInterfaceChanged)
            self.navigationInterface.setCurrentItem(routeKey)
            qrouter.setDefaultRouteKey(self.stackedWidget, routeKey)

        self._updateStackedBackground()

        return item

    def removeInterface(self, interface, isDelete=False):
        self.navigationInterface.removeWidget(interface.objectName())
        self.stackedWidget.removeWidget(interface)
        interface.hide()

        if isDelete:
            interface.deleteLater()


class SplitTitleBar(TitleBar):

    def __init__(self, parent: Optional[QWidget]) -> None:
        super().__init__(parent)
        # add window icon
        self.iconLabel = QLabel(self)
        self.iconLabel.setFixedSize(18, 18)
        self.hBoxLayout.insertSpacing(0, 12)
        self.hBoxLayout.insertWidget(1, self.iconLabel, 0, Qt.AlignLeft | Qt.AlignBottom)
        self.window().windowIconChanged.connect(self.setIcon)

        # add title label
        self.titleLabel = QLabel(self)
        self.hBoxLayout.insertWidget(2, self.titleLabel, 0, Qt.AlignLeft | Qt.AlignBottom)
        self.titleLabel.setObjectName('titleLabel')
        self.window().windowTitleChanged.connect(self.setTitle)

        FluentStyleSheet.FLUENT_WINDOW.apply(self)

    def setTitle(self, title):
        self.titleLabel.setText(title)
        self.titleLabel.adjustSize()

    def setIcon(self, icon):
        self.iconLabel.setPixmap(QIcon(icon).pixmap(18, 18))


class SplitFluentWindow(FluentWindow):
    """ Fluent window with split style """

    def __init__(self, parent: Optional[QWidget] = None,
                 autoResizeNavigation: bool = False, autoExpandWidth: bool = False,
                 autoDetectContentMinimumWidth: bool = False) -> None:
        super().__init__(
            parent,
            autoResizeNavigation=autoResizeNavigation,
            autoExpandWidth=autoExpandWidth,
            autoDetectContentMinimumWidth=autoDetectContentMinimumWidth,
        )
        self.setTitleBar(SplitTitleBar(self))

        if sys.platform == "darwin":
            self.titleBar.setFixedHeight(48)

        self._autoContentTopInset = None
        self.widgetLayout.setContentsMargins(0, 0, 0, 0)
        self._syncNavigationTitleBarInset()

        self.titleBar.raise_()
        self.navigationInterface.displayModeChanged.connect(self.titleBar.raise_)


class FluentBackgroundTheme:
    """ Fluent background theme """
    DEFAULT = (QColor(243, 243, 243), QColor(32, 32, 32))   # light, dark
    DEFAULT_BLUE = (QColor(240, 244, 249), QColor(25, 33, 42))


class TopNavigationFluentWindow(FluentWindowBase):
    """ Fluent window with top navigation bar """

    def __init__(self, parent: Optional[QWidget] = None, showReturnButton: bool = False) -> None:
        """
        Parameters
        ----------
        parent: QWidget
            parent widget
            
        showReturnButton: bool
            whether to show return button in navigation bar
        """
        super().__init__(parent)
        self.setTitleBar(FluentTitleBar(self))

        from ..components.navigation import TopNavigationBar
        self.navigationBar = TopNavigationBar(self, showReturnButton=showReturnButton)
        self.navigationInterface = self.navigationBar  # For compatibility with base class
        
        self.vBoxLayout = QVBoxLayout()

        # initialize layout
        self.hBoxLayout.addLayout(self.vBoxLayout, 1)
        self.vBoxLayout.setContentsMargins(0, 48, 0, 0)
        self.vBoxLayout.setSpacing(0)
        
        self.vBoxLayout.addWidget(self.navigationBar)
        self.vBoxLayout.addWidget(self.stackedWidget, 1)

        self.titleBar.raise_()

    def addSubInterface(self, interface: QWidget, icon: Union[FluentIconBase, QIcon, str], text: str,
                        selectedIcon=None, position=NavigationItemPosition.SCROLL, 
                        isTransparent=False) -> 'TopNavigationBarPushButton':  # noqa: F821
        """ add sub interface, the object name of `interface` should be set already
        before calling this method

        Parameters
        ----------
        interface: QWidget
            the subinterface to be added

        icon: FluentIconBase | QIcon | str
            the icon of navigation item

        text: str
            the text of navigation item

        selectedIcon: str | QIcon | FluentIconBase
            the icon of navigation item in selected state

        position: NavigationItemPosition
            the position of navigation item (TOP->LEFT, SCROLL->SCROLL, BOTTOM->RIGHT)
            
        isTransparent: bool
            whether to use transparent background

        Returns
        -------
        TopNavigationBarPushButton
            the created navigation button
        """
        if not interface.objectName():
            raise ValueError("The object name of `interface` can't be empty string.")

        interface.setProperty("isStackedTransparent", isTransparent)
        self.stackedWidget.addWidget(interface)

        # add navigation item
        routeKey = interface.objectName()
        item = self.navigationBar.addItem(
            routeKey=routeKey,
            icon=icon,
            text=text,
            onClick=lambda: self.switchTo(interface),
            selectedIcon=selectedIcon,
            position=position
        )

        # initialize selected item
        if self.stackedWidget.count() == 1:
            self.navigationBar.setStackedWidget(self.stackedWidget)
            self.stackedWidget.currentChanged.connect(self._onCurrentInterfaceChanged)
            self.navigationBar.setCurrentItem(routeKey)
            qrouter.setDefaultRouteKey(self.stackedWidget, routeKey)

        self._updateStackedBackground()

        return item

    def removeInterface(self, interface: QWidget, isDelete=False):
        """ remove sub interface

        Parameters
        ----------
        interface: QWidget
            sub interface to be removed

        isDelete: bool
            whether to delete the sub interface
        """
        self.navigationBar.removeWidget(interface.objectName())
        self.stackedWidget.removeWidget(interface)
        interface.hide()

        if isDelete:
            interface.deleteLater()

    def setResponsiveWidth(self, hideWidth: int, showWidth: int):
        """ set responsive width thresholds for navigation text
        
        Parameters
        ----------
        hideWidth: int
            window width threshold to hide text (show icon only)
            
        showWidth: int
            window width threshold to show text
        """
        self.navigationBar.setResponsiveWidth(hideWidth, showWidth)
