# coding:utf-8
"""M5 FluentDockWidget and FluentDockHost built on native QDockWidget + QMainWindow."""
from typing import Dict, List, Optional, Union
import weakref

from PySide6.QtCore import QByteArray, QEvent, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QWidget,
)

from ...common.config import qconfig
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ..widgets.table_view import (
    _resolve_effective_material,
    _resolve_surface_color,
    _subscribe_surface,
)
from ._m5_utils import isQtValid, safeDisconnect


def _get_dock_material_controller(window: Optional[QWidget]):
    """Lazily resolve window.material_controller.controller_for when available."""
    if window is None or not isQtValid(window):
        return None
    try:
        from ...window.material_controller import controller_for
        return controller_for(window)
    except Exception:
        return None

_DEFAULT_DOCK_FEATURES = (
    QDockWidget.DockWidgetFeature.DockWidgetMovable
    | QDockWidget.DockWidgetFeature.DockWidgetFloatable
    | QDockWidget.DockWidgetFeature.DockWidgetClosable
)

_ALL_AREAS = Qt.DockWidgetArea.AllDockWidgetAreas


def isSupportedDockHost(host: Optional[QWidget]) -> bool:
    """Return True if host is a QMainWindow capable of native QDockWidget docking.

    Note: FluentWindow, MSFluentWindow, SplitFluentWindow, TopNavigationFluentWindow,
    FluentWidget, and DrawerWindow inherit from QWidget (not QMainWindow), so they
    cannot host QDockWidget directly. Embed a FluentDockHost inside their content area.
    """
    return isinstance(host, QMainWindow)


class _FluentDockTitleBar(QFrame):
    """M2-themed title bar for FluentDockWidget preserving native Qt drag-to-dock."""

    def __init__(self, dock: "FluentDockWidget"):
        super().__init__(dock)
        self._dock_ref = weakref.ref(dock)
        self.setObjectName("fluentDockTitleBar")

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 2, 4, 2)
        self._layout.setSpacing(4)

        self._titleLabel = QLabel(dock.windowTitle(), self)
        self._titleLabel.setObjectName("fluentDockTitleLabel")

        self._floatBtn = QPushButton("⧉", self)
        self._floatBtn.setObjectName("fluentDockFloatBtn")
        self._floatBtn.setFocusPolicy(Qt.StrongFocus)
        self._floatBtn.setAccessibleName("浮动或停靠")
        self._floatBtn.setToolTip("切换浮动/停靠")
        self._floatBtn.clicked.connect(self._onFloatClicked)

        self._closeBtn = QPushButton("×", self)
        self._closeBtn.setObjectName("fluentDockCloseBtn")
        self._closeBtn.setFocusPolicy(Qt.StrongFocus)
        self._closeBtn.setAccessibleName("关闭停靠面板")
        self._closeBtn.setToolTip("关闭（可从视图菜单重新打开）")
        self._closeBtn.clicked.connect(self._onCloseClicked)

        self._layout.addWidget(self._titleLabel, 1)
        self._layout.addWidget(self._floatBtn)
        self._layout.addWidget(self._closeBtn)

        self.syncFeatures(dock.features())
        self.syncFloating(dock.isFloating())

    def setTitle(self, title: str):
        self._titleLabel.setText(str(title))

    def syncFeatures(self, features):
        floatable = bool(features & QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        closable = bool(features & QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self._floatBtn.setVisible(floatable)
        self._closeBtn.setVisible(closable)

    def syncFloating(self, floating: bool):
        if floating:
            self._floatBtn.setText("↙")
            self._floatBtn.setToolTip("停靠回主窗口")
            self._floatBtn.setAccessibleName("停靠回主窗口")
        else:
            self._floatBtn.setText("⧉")
            self._floatBtn.setToolTip("切换为浮动窗口")
            self._floatBtn.setAccessibleName("切换为浮动窗口")

    def _onFloatClicked(self):
        dock = self._dock_ref()
        if dock is not None and isQtValid(dock):
            dock.setFloating(not dock.isFloating())

    def _onCloseClicked(self):
        dock = self._dock_ref()
        if dock is not None and isQtValid(dock):
            dock.close()

    def mouseDoubleClickEvent(self, event):
        dock = self._dock_ref()
        if (
            event.button() == Qt.LeftButton
            and dock is not None
            and isQtValid(dock)
            and bool(dock.features() & QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        ):
            dock.setFloating(not dock.isFloating())
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def applyTokens(self, dock: "FluentDockWidget"):
        h = int(designMetric("dockTitleHeight", widget=dock, default=32))
        btn_size = max(20, h - 8)
        self.setFixedHeight(h)
        self._floatBtn.setFixedSize(btn_size, btn_size)
        self._closeBtn.setFixedSize(btn_size, btn_size)


class FluentDockWidget(QDockWidget):
    """Fluent-styled QDockWidget adapter supporting native Qt docking capabilities.

    Supports:
      - Four-way docking (Left / Right / Top / Bottom)
      - Floating and re-docking
      - Native tabifying via QMainWindow.tabifyDockWidget / FluentDockHost.tabifyDocks
      - Close & reopen via close()/show() and toggleViewAction()
      - Deterministic layout persistence via stable objectName + saveState/restoreState
    """

    materialHostRebound = Signal(object, bool)  # (target_window, is_floating)

    def __init__(
        self,
        title: str = "",
        parent: Optional[QWidget] = None,
        objectName: Optional[str] = None,
        widget: Optional[QWidget] = None,
        allowedAreas: Qt.DockWidgetArea = _ALL_AREAS,
        features: QDockWidget.DockWidgetFeature = _DEFAULT_DOCK_FEATURES,
        useCustomTitleBar: bool = True,
    ):
        super().__init__(str(title), parent)
        self._boundMaterialWindowRef = None
        self._boundControllerRef = None
        self._lastDockedHostWindowRef = None
        if objectName:
            self.setObjectName(str(objectName))
        self.setAllowedAreas(allowedAreas)
        self.setFeatures(features)
        self.setAccessibleName(str(title))

        self._customTitleBar: Optional[_FluentDockTitleBar] = None
        if useCustomTitleBar:
            self._customTitleBar = _FluentDockTitleBar(self)
            self.setTitleBarWidget(self._customTitleBar)

        self.windowTitleChanged.connect(self._onWindowTitleChanged)
        self.featuresChanged.connect(self._onFeaturesChanged)
        self.topLevelChanged.connect(self._onTopLevelChanged)

        if widget is not None:
            self.setWidget(widget)

        self.rebindMaterialHost(refresh=self.isFloating())

    def _disconnectBoundController(self):
        prev = self._boundControllerRef() if self._boundControllerRef is not None else None
        self._boundControllerRef = None
        if prev is not None and isQtValid(prev):
            try:
                prev.resultChanged.disconnect(self._onMaterialResultChanged)
            except Exception:
                pass

    def boundMaterialWindow(self) -> Optional[QWidget]:
        """Return the top-level window currently bound for this dock's material lifecycle."""
        if self._boundMaterialWindowRef is None:
            return None
        w = self._boundMaterialWindowRef()
        return w if (w is not None and isQtValid(w)) else None

    def boundMaterialController(self):
        """Return the WindowMaterialController currently bound to this dock (if available)."""
        if self._boundControllerRef is None:
            return None
        ctrl = self._boundControllerRef()
        return ctrl if (ctrl is not None and isQtValid(ctrl)) else None

    def rebindMaterialHost(self, *, refresh: bool = True):
        """Re-bind material controller and surface hub for floating vs docked top-level host."""
        if not isQtValid(self):
            return None

        self._disconnectBoundController()

        floating = bool(self.isFloating() or self.isWindow())
        target: Optional[QWidget] = None
        ctrl = None

        if floating:
            target = self
            ctrl = _get_dock_material_controller(self)
            if ctrl is not None:
                try:
                    ctrl.resultChanged.connect(self._onMaterialResultChanged)
                except Exception:
                    pass
                if refresh and hasattr(ctrl, "refresh"):
                    try:
                        ctrl.refresh()
                    except Exception:
                        pass
            elif self.property("fluentMaterial") is None and self._lastDockedHostWindowRef is not None:
                host_win = self._lastDockedHostWindowRef()
                if host_win is not None and isQtValid(host_win):
                    inherited = host_win.property("fluentMaterial")
                    if inherited is not None:
                        self.setProperty("fluentMaterial", inherited)
        else:
            host_win = self.window()
            if host_win is not None and host_win is not self and isQtValid(host_win):
                target = host_win
                self._lastDockedHostWindowRef = weakref.ref(host_win)
                ctrl = _get_dock_material_controller(host_win)
                if ctrl is not None:
                    try:
                        ctrl.resultChanged.connect(self._onMaterialResultChanged)
                    except Exception:
                        pass

        self._boundMaterialWindowRef = weakref.ref(target) if target is not None else None
        self._boundControllerRef = weakref.ref(ctrl) if ctrl is not None else None

        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self.materialHostRebound.emit(target, floating)
        return ctrl

    def _onMaterialResultChanged(self, _result=None):
        self._applyDesignTokens()

    def attachToHost(
        self,
        host: QMainWindow,
        area: Qt.DockWidgetArea = Qt.DockWidgetArea.LeftDockWidgetArea,
    ):
        """Attach this dock widget to a supported QMainWindow host.

        Raises TypeError if host is not a QMainWindow (e.g. FluentWindow or plain QWidget).
        """
        if not isSupportedDockHost(host):
            raise TypeError(
                f"宿主类型 {type(host).__name__} 不直接支持 QDockWidget 停靠。"
                "FluentWindow / MSFluentWindow / TopNavigationFluentWindow / FluentWidget / "
                "DrawerWindow 均继承自 QWidget；请在其内容区嵌入 FluentDockHost（QMainWindow 子类），"
                "或直接使用 QMainWindow / qframelesswindow_liber.FramelessMainWindow 作为宿主。"
            )
        if isinstance(host, FluentDockHost):
            host.addDock(self, area=area)
        else:
            host.addDockWidget(area, self)
        self.rebindMaterialHost(refresh=self.isFloating())

    def dockTitleBar(self) -> Optional[_FluentDockTitleBar]:
        return self._customTitleBar

    def _onWindowTitleChanged(self, title: str):
        self.setAccessibleName(str(title))
        if self._customTitleBar is not None and isQtValid(self._customTitleBar):
            self._customTitleBar.setTitle(title)

    def _onFeaturesChanged(self, features):
        if self._customTitleBar is not None and isQtValid(self._customTitleBar):
            self._customTitleBar.syncFeatures(features)

    def _onTopLevelChanged(self, floating: bool):
        if self._customTitleBar is not None and isQtValid(self._customTitleBar):
            self._customTitleBar.syncFloating(floating)
        self.rebindMaterialHost(refresh=bool(floating))

    def showEvent(self, event):
        super().showEvent(event)
        if self.isFloating():
            self.rebindMaterialHost(refresh=True)
        else:
            _subscribe_surface(self, self._applyDesignTokens)
            self._applyDesignTokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is None or not isQtValid(self):
            return
        et = event.type()
        if et == QEvent.Type.ParentChange:
            self.rebindMaterialHost(refresh=self.isFloating())
        elif et == QEvent.Type.WinIdChange and self.isFloating():
            self.rebindMaterialHost(refresh=True)
        elif et == QEvent.Type.DynamicPropertyChange:
            self._applyDesignTokens()

    def closeEvent(self, event):
        self._disconnectBoundController()
        super().closeEvent(event)

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        theme = qconfig.theme
        hc = _resolve_effective_material(self) == "high_contrast"
        role = "popup" if self.isFloating() else "card"
        bg_surface = colorToQss(_resolve_surface_color(self, role, "normal"))
        bg_alt = colorToQss(semanticColor(SemanticColor.BG_ALT, theme=theme, widget=self))
        bg_hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=self))
        bg_pressed = colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=self))
        focus_ring = colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=self))
        title_font_px = int(designMetric("dockTitleFontSize", widget=self, default=13))
        focus_w = int(designMetric("focusRingWidth", widget=self, default=2))
        radius = int(designMetric("controlRadius", widget=self, default=4))
        bw = 2 if hc else 1

        if self._customTitleBar is not None and isQtValid(self._customTitleBar):
            self._customTitleBar.applyTokens(self)

        self.setStyleSheet(
            f"""
            FluentDockWidget {{
                background: {bg_surface};
                border: {bw}px solid {border};
                color: {text};
            }}
            QFrame#fluentDockTitleBar {{
                background: {bg_alt};
                border-bottom: {bw}px solid {border};
            }}
            QLabel#fluentDockTitleLabel {{
                color: {text};
                font-size: {title_font_px}px;
                font-weight: 600;
            }}
            QPushButton#fluentDockFloatBtn, QPushButton#fluentDockCloseBtn {{
                color: {text};
                background: transparent;
                border: none;
                border-radius: {radius}px;
                font-size: 13px;
            }}
            QPushButton#fluentDockFloatBtn:hover, QPushButton#fluentDockCloseBtn:hover {{
                background: {bg_hover};
            }}
            QPushButton#fluentDockFloatBtn:pressed, QPushButton#fluentDockCloseBtn:pressed {{
                background: {bg_pressed};
            }}
            QPushButton#fluentDockFloatBtn:focus, QPushButton#fluentDockCloseBtn:focus {{
                border: {focus_w}px solid {focus_ring};
            }}
            """
        )
        inner = self.widget()
        if inner is not None and isQtValid(inner):
            inner.update()


class FluentDockHost(QMainWindow):
    """QMainWindow-based dock host with stable objectName registry and layout persistence.

    Can be used as a standalone top-level window OR embedded as a child widget inside
    FluentWindow / MSFluentWindow / TopNavigationFluentWindow / any QWidget.
    """

    layoutRestored = Signal(bool)
    defaultLayoutRestored = Signal(bool)
    dockRegistered = Signal(str, object)
    dockUnregistered = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None, stateVersion: int = 1):
        super().__init__(parent)
        if parent is not None:
            # Ensure embedded QMainWindow behaves as a regular child widget
            self.setWindowFlags(Qt.WindowType.Widget)
        self._stateVersion = int(stateVersion)
        self._defaultLayoutState: Optional[QByteArray] = None
        self._docks: Dict[str, weakref.ref] = {}
        self.setDockNestingEnabled(True)
        self.setTabPosition(
            Qt.DockWidgetArea.AllDockWidgetAreas,
            self.tabPosition(Qt.DockWidgetArea.TopDockWidgetArea),
        )
        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is not None and event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applyDesignTokens)
            self._applyDesignTokens()

    # ------------------------------------------------------------------
    # Dock registration & management
    # ------------------------------------------------------------------
    def _findRegistryEntry(self, dockOrName: Union[str, QDockWidget]):
        """Return (registry_key, dock) only for docks actually registered in this host."""
        self._cleanupRegistry()
        if isinstance(dockOrName, str):
            key = dockOrName.strip()
            ref = self._docks.get(key)
            dock = ref() if ref is not None else None
            if dock is not None and isQtValid(dock):
                return key, dock
            return None, None
        if isinstance(dockOrName, QDockWidget) and isQtValid(dockOrName):
            for key, ref in self._docks.items():
                if ref() is dockOrName:
                    return key, dockOrName
        return None, None

    def _resolveDock(self, dockOrName: Union[str, QDockWidget]) -> Optional[QDockWidget]:
        _key, dock = self._findRegistryEntry(dockOrName)
        return dock

    def _cleanupRegistry(self):
        dead = []
        for name, ref in list(self._docks.items()):
            d = ref()
            if d is None or not isQtValid(d):
                dead.append(name)
        for name in dead:
            self._docks.pop(name, None)

    def addDock(
        self,
        dock: QDockWidget,
        area: Qt.DockWidgetArea = Qt.DockWidgetArea.LeftDockWidgetArea,
        objectName: Optional[str] = None,
    ) -> QDockWidget:
        """Register and dock a QDockWidget / FluentDockWidget with a validated unique objectName.

        Validation is performed BEFORE mutating dock.objectName() or the registry so
        conflicts leave both the widget and host state unchanged.
        """
        raw_name = dock.objectName() if objectName is None else str(objectName)
        name = raw_name.strip()
        if not name:
            raise ValueError(
                "停靠面板必须设置非空的稳定 objectName，以保证保存/恢复布局可靠。"
            )
        self._cleanupRegistry()
        existing = self._resolveDock(name)
        if existing is not None and existing is not dock:
            raise ValueError(f"objectName {name!r} 已被其他停靠面板使用，请保证唯一。")

        # Find any previous key pointing to this same dock instance (atomic rename)
        old_key, _ = self._findRegistryEntry(dock)
        if dock.objectName() != name:
            dock.setObjectName(name)
        if old_key is not None and old_key != name:
            self._docks.pop(old_key, None)

        self._docks[name] = weakref.ref(dock)
        self.addDockWidget(area, dock)
        if isinstance(dock, FluentDockWidget):
            dock.rebindMaterialHost(refresh=dock.isFloating())

        h_ref = weakref.ref(self)
        d_ref = weakref.ref(dock)

        def _onDestroyed(_obj=None, expected=d_ref):
            host = h_ref()
            if host is None:
                return
            for k, r in list(host._docks.items()):
                cur = r()
                if cur is None or cur is expected():
                    host._docks.pop(k, None)

        try:
            dock.destroyed.connect(_onDestroyed)
        except (RuntimeError, TypeError, AttributeError):
            pass

        self.dockRegistered.emit(name, dock)
        return dock

    def unregisterDock(
        self,
        dockOrName: Union[str, QDockWidget],
        deleteWidget: bool = False,
    ) -> Optional[QDockWidget]:
        """Remove a dock widget owned by this host and clean up registry state."""
        key, dock = self._findRegistryEntry(dockOrName)
        if key is None or dock is None:
            return None
        self._docks.pop(key, None)
        self.removeDockWidget(dock)
        if deleteWidget:
            dock.deleteLater()
        else:
            dock.setParent(None)
        self.dockUnregistered.emit(key)
        return dock

    def dockWidget(self, objectName: str) -> Optional[QDockWidget]:
        self._cleanupRegistry()
        return self._resolveDock(objectName)

    def dockWidgets(self) -> List[QDockWidget]:
        self._cleanupRegistry()
        result = []
        for ref in self._docks.values():
            d = ref()
            if d is not None and isQtValid(d):
                result.append(d)
        return result

    def dockNames(self) -> List[str]:
        self._cleanupRegistry()
        return list(self._docks.keys())

    def tabifyDocks(
        self,
        first: Union[str, QDockWidget],
        second: Union[str, QDockWidget],
    ) -> bool:
        """Tabify two registered dock widgets using native Qt tabifyDockWidget."""
        d1 = self._resolveDock(first)
        d2 = self._resolveDock(second)
        if d1 is None or d2 is None or d1 is d2:
            return False
        self.tabifyDockWidget(d1, d2)
        return True

    def showDock(self, dockOrName: Union[str, QDockWidget]) -> bool:
        dock = self._resolveDock(dockOrName)
        if dock is None:
            return False
        dock.show()
        dock.raise_()
        return True

    def hideDock(self, dockOrName: Union[str, QDockWidget]) -> bool:
        dock = self._resolveDock(dockOrName)
        if dock is None:
            return False
        dock.hide()
        return True

    def toggleDock(self, dockOrName: Union[str, QDockWidget]) -> bool:
        dock = self._resolveDock(dockOrName)
        if dock is None:
            return False
        if dock.isVisible():
            dock.hide()
        else:
            dock.show()
            dock.raise_()
        return True

    def dockToggleActions(self) -> List[QAction]:
        return [d.toggleViewAction() for d in self.dockWidgets()]

    def createViewMenu(self, title: str = "视图", includeResetAction: bool = True) -> QMenu:
        menu = QMenu(title, self)
        for d in self.dockWidgets():
            menu.addAction(d.toggleViewAction())
        if includeResetAction:
            menu.addSeparator()
            reset_action = QAction("恢复默认布局", menu)
            reset_action.triggered.connect(lambda: self.restoreDefaultLayout())
            menu.addAction(reset_action)
        return menu

    # ------------------------------------------------------------------
    # State persistence & default layout recovery
    # ------------------------------------------------------------------
    def _validateObjectNames(self):
        self._cleanupRegistry()
        seen = set()
        for name, ref in self._docks.items():
            d = ref()
            if d is None or not isQtValid(d):
                continue
            cur = d.objectName().strip()
            if not cur:
                raise ValueError("存在未设置 objectName 的停靠面板，无法稳定保存布局。")
            if d.objectName() != name or cur != name:
                raise ValueError(
                    f"停靠面板 objectName 已被外部修改（注册名 {name!r}，当前 {d.objectName()!r}）。"
                )
            if cur in seen:
                raise ValueError(f"存在重复的停靠面板 objectName: {cur!r}。")
            seen.add(cur)

    def saveLayoutState(self, version: Optional[int] = None) -> QByteArray:
        """Capture native QMainWindow dock state as QByteArray."""
        self._validateObjectNames()
        ver = self._stateVersion if version is None else int(version)
        return self.saveState(ver)

    def restoreLayoutState(self, state: QByteArray, version: Optional[int] = None) -> bool:
        """Restore native QMainWindow dock state from QByteArray."""
        if state is None or not isinstance(state, QByteArray) or state.isEmpty():
            self.layoutRestored.emit(False)
            return False
        ver = self._stateVersion if version is None else int(version)
        ok = bool(self.restoreState(state, ver))
        self.layoutRestored.emit(ok)
        return ok

    def captureDefaultLayout(self, version: Optional[int] = None) -> QByteArray:
        """Snapshot the current dock arrangement as the default layout."""
        state = self.saveLayoutState(version=version)
        self._defaultLayoutState = QByteArray(state)
        return QByteArray(state)

    def hasDefaultLayout(self) -> bool:
        return self._defaultLayoutState is not None and not self._defaultLayoutState.isEmpty()

    def restoreDefaultLayout(self, version: Optional[int] = None) -> bool:
        """Restore the previously captured default dock layout."""
        if not self.hasDefaultLayout():
            self.defaultLayoutRestored.emit(False)
            return False
        ver = self._stateVersion if version is None else int(version)
        ok = bool(self.restoreState(self._defaultLayoutState, ver))
        # Ensure floating/hidden docks revert cleanly when snapshot was captured docked
        self.defaultLayoutRestored.emit(ok)
        return ok

    # ------------------------------------------------------------------
    # Design tokens
    # ------------------------------------------------------------------
    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        theme = qconfig.theme
        base_c = _resolve_surface_color(self, "base", "normal")
        bg_base = "transparent" if base_c.alpha() == 0 else colorToQss(base_c)
        bg_surface = colorToQss(_resolve_surface_color(self, "card", "normal"))
        bg_alt = colorToQss(semanticColor(SemanticColor.BG_ALT, theme=theme, widget=self))
        bg_hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=self))
        text_sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, theme=theme, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, theme=theme, widget=self))

        self.setStyleSheet(
            f"""
            FluentDockHost {{
                background: {bg_base};
                color: {text};
            }}
            FluentDockHost::separator {{
                background: {border};
                width: 4px;
                height: 4px;
            }}
            FluentDockHost::separator:hover {{
                background: {accent};
            }}
            FluentDockHost QMenuBar {{
                background: {bg_alt};
                color: {text};
                border-bottom: 1px solid {border};
            }}
            FluentDockHost QMenuBar::item {{
                background: transparent;
                color: {text};
                padding: 4px 10px;
            }}
            FluentDockHost QMenuBar::item:selected {{
                background: {bg_hover};
            }}
            FluentDockHost QMenu {{
                background: {bg_surface};
                color: {text};
                border: 1px solid {border};
            }}
            FluentDockHost QMenu::item {{
                padding: 5px 18px;
                color: {text};
            }}
            FluentDockHost QMenu::item:selected {{
                background: {bg_hover};
            }}
            FluentDockHost QStatusBar {{
                background: {bg_alt};
                color: {text_sec};
                border-top: 1px solid {border};
            }}
            FluentDockHost QStatusBar QLabel {{
                color: {text_sec};
                background: transparent;
            }}
            FluentDockHost QTabWidget::pane {{
                background: {bg_base};
                border: 1px solid {border};
            }}
            FluentDockHost QTabBar {{
                background: {bg_base};
            }}
            FluentDockHost QTabBar::tab {{
                background: {bg_base};
                color: {text_sec};
                border: 1px solid {border};
                padding: 4px 10px;
                margin-right: 1px;
            }}
            FluentDockHost QTabBar::tab:selected {{
                background: {bg_surface};
                color: {text};
                border-bottom: 2px solid {accent};
            }}
            FluentDockHost QTabBar::tab:hover:!selected {{
                background: {bg_hover};
                color: {text};
            }}
            """
        )
