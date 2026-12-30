# coding:utf-8
from enum import Enum
import re
import weakref
from PySide6.QtCore import (
    Qt,
    QUrl,
    QFile,
    QTextStream,
    QTimer,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QApplication, QLabel, QVBoxLayout
# Import QtQml before QtQuickWidgets: on some PySide6/Linux setups importing
# PySide6.QtQml for the first time after QtQuickWidgets can segfault.
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuickWidgets import QQuickWidget

from fluentkit.window.fluent_window import FluentWindowBase
from fluentkit.common.config import qconfig, Theme, isDarkTheme, WindowEffect
from fluentkit.common.style_sheet import setTheme
from fluentkit.common.icon import FluentIcon
from fluentkit.components.navigation.navigation_panel import NavigationItemPosition

from .communication_bridge import CommunicationBridge
from .qml_manager import HybridQml, ensure_hybrid_qml_types_registered
from .icon_provider import FluentIconImageProvider


def _get_material_controller(window: QWidget):
    """Lazily resolve window.material_controller.controller_for when available."""
    try:
        from fluentkit.window.material_controller import controller_for
        return controller_for(window)
    except Exception:
        return None


def _get_hybrid_surface_color(window: QWidget, role: str, state: str = "normal"):
    """Lazily query common.material_surface.surface_color when available."""
    try:
        from fluentkit.common.material_surface import surface_color
        return QColor(surface_color(window, role, state))
    except Exception:
        return None


def _qcolor_to_qml_hex(color: QColor) -> str:
    if color.alpha() < 255:
        return color.name(QColor.NameFormat.HexArgb)
    return color.name(QColor.NameFormat.HexRgb)


def _normalize_effective_material(value) -> str:
    if value is None:
        return ""
    if isinstance(value, Enum):
        value = value.value
    if not isinstance(value, str):
        return ""
    norm = value.strip().lower()
    if norm == "disable":
        return "solid"
    return norm


def _material_to_bridge_effect(material: str) -> str:
    if material == "mica":
        return "Mica"
    if material == "mica_alt":
        return "MicaAlt"
    if material == "acrylic":
        return "Acrylic"
    return "None"


class FluentHybridWindow(FluentWindowBase):
    """Fluent Hybrid Window with QML TitleBar and Sidebar"""

    def __init__(self, parent=None):
        # Force Software Rendering for QQuickWidget compatibility
        # QQuickWindow.setGraphicsApi(QSGRendererInterface.Software)

        # Ensure bridge exists before super().__init__() triggers resizeEvent on Qt 6.12+
        self.bridge = None
        self._materialControllerRef = None

        # Register custom SvgIconItem once before creating any QQuickWidget/QQmlEngine
        ensure_hybrid_qml_types_registered()

        super().__init__(parent)

        self.navigationItems = []
        self._styles = {"Light": {}, "Dark": {}}
        self.styleMap = QQmlPropertyMap(self)

        # 1. Initialize Communication Bridge (owned by this window)
        self.bridge = CommunicationBridge(window=self, parent=self)

        # 2. Setup QML Title Bar
        self.titleBarContainer = QQuickWidget(self)
        self.titleBarContainer.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.titleBarContainer.setFixedHeight(48)
        self.titleBarContainer.setAttribute(Qt.WA_AlwaysStackOnTop)
        self.titleBarContainer.setClearColor(Qt.transparent)

        # Replace default title bar
        self.setTitleBar(self.titleBarContainer)

        # Workaround for FramelessWindow nativeEvent accessing maxBtn
        class DummyButton:
            def setState(self, state):
                pass

        self.titleBarContainer.maxBtn = DummyButton()

        # 3. Setup QML Sidebar
        self.sidebarContainer = QQuickWidget(self)
        self.sidebarContainer.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.sidebarContainer.setFixedWidth(200)  # Default width, adjustable
        self.sidebarContainer.setClearColor(Qt.transparent)

        # 4. Layout (hBoxLayout inherited from FluentWindowBase)
        # FluentWindowBase creates self.hBoxLayout = QHBoxLayout(self)
        # We add sidebar and stackedWidget
        self.hBoxLayout.setContentsMargins(0, 48, 0, 0)  # Top margin for title bar
        self.hBoxLayout.addWidget(self.sidebarContainer)
        self.hBoxLayout.addWidget(self.stackedWidget)

        # 5. Load Style and QML
        self._loadStyle()
        self._initQml()

    def _setupWindowEffectFix(self):
        """Skip hidden QOpenGLWidget in hybrid windows.

        FluentWidget attaches a hidden QOpenGLWidget to stabilize DWM effects on
        pure QWidget windows, which forces the top-level window onto OpenGL.
        In Qt 6.12+ on Windows, QQuickWidget defaults to Direct3D11/QRhi and
        fails with "Failed to get a QRhi from the top-level widget's window"
        when paired with a QOpenGLWidget, leaving title bar and sidebar blank.
        """
        self._windowEffectFixWidget = None

    def _hybridMaterialController(self):
        """Return and bind the unified WindowMaterialController for this window if present."""
        ctrl = _get_material_controller(self)
        prev = self._materialControllerRef() if self._materialControllerRef is not None else None
        if ctrl is not prev:
            if prev is not None:
                try:
                    prev.resultChanged.disconnect(self._onMaterialResultChanged)
                except Exception:
                    pass
            self._materialControllerRef = weakref.ref(ctrl) if ctrl is not None else None
            if ctrl is not None and hasattr(ctrl, "resultChanged"):
                try:
                    ctrl.resultChanged.connect(self._onMaterialResultChanged)
                except Exception:
                    pass
        return ctrl

    def _disconnectMaterialController(self):
        prev = self._materialControllerRef() if self._materialControllerRef is not None else None
        self._materialControllerRef = None
        if prev is not None:
            try:
                prev.resultChanged.disconnect(self._onMaterialResultChanged)
            except Exception:
                pass

    def _resolveEffectiveMaterial(self, result=None) -> str:
        if result is not None:
            eff = _normalize_effective_material(getattr(result, "effective", None))
            if eff:
                return eff
        prop = _normalize_effective_material(self.property("fluentMaterial"))
        if prop:
            return prop
        if self.isMicaEffectEnabled():
            return "mica"
        if self.isAcrylicEffectEnabled():
            return "acrylic"
        return "solid"

    def _syncBridgeMaterial(self, result=None):
        eff = self._resolveEffectiveMaterial(result)
        if getattr(self, "bridge", None):
            self.bridge.setMaterialMode(eff)
            self.bridge.setWindowEffect(_material_to_bridge_effect(eff))
        return eff

    def _onMaterialResultChanged(self, result):
        eff = self._syncBridgeMaterial(result)
        self._updateStyleMap()
        if eff in ("solid", "high_contrast"):
            isDark = isDarkTheme()
            base_color = _get_hybrid_surface_color(self, "base", "normal")
            if base_color is None or base_color.alpha() == 0:
                base_color = QColor(32, 32, 32) if isDark else QColor(243, 243, 243)
            self.setBackgroundColor(base_color)
        QTimer.singleShot(0, self._refreshQmlSurfaces)

    def setWindowEffect(self, effect: WindowEffect):
        ctrl = self._hybridMaterialController()
        if ctrl is not None:
            if effect == WindowEffect.MICA:
                mode = "mica"
            elif effect == WindowEffect.ACRYLIC:
                mode = "acrylic"
            else:
                mode = "solid"
            ctrl.set_request(mode)
            self._syncBridgeMaterial(getattr(ctrl, "result", None))
            self._updateStyleMap()
            QTimer.singleShot(0, self._refreshQmlSurfaces)
            return

        super().setWindowEffect(effect)
        self._syncBridgeMaterial()
        self._updateStyleMap()

    def setWindowTitle(self, title: str):
        super().setWindowTitle(title)
        if getattr(self, "bridge", None):
            self.bridge.setWindowTitle(title)

    def _loadStyle(self):
        """Load and parse QSS from resource"""
        # Load theme styles
        for path in [":/qss/qss/light/theme.qss", ":/qss/qss/dark/theme.qss"]:
            file = QFile(path)
            if file.open(QFile.ReadOnly | QFile.Text):
                stream = QTextStream(file)
                qss = stream.readAll()
                file.close()
                self._parseQss(qss)

    def _parseQss(self, qss):
        # Find blocks: QObject[theme="Name"] { ... }
        pattern = re.compile(r'QObject\[theme="(\w+)"\]\s*\{([^}]+)\}')
        matches = pattern.findall(qss)

        for theme, content in matches:
            # Parse properties: qproperty-name: value;
            # Value might contain rgba(...) so match until semicolon
            prop_pattern = re.compile(r"qproperty-([\w]+):\s*([^;]+);")
            props = prop_pattern.findall(content)
            for key, value in props:
                self._styles[theme][key] = value.strip()

    def _updateStyleMap(self):
        """Update the style map based on current theme and resolved material surface."""
        styles = getattr(self, "_styles", None)
        if not isinstance(styles, dict):
            return
        theme = "Dark" if isDarkTheme() else "Light"
        props = dict(styles.get(theme, {}))

        base_c = _get_hybrid_surface_color(self, "base", "normal")
        nav_c = _get_hybrid_surface_color(self, "nav", "normal")
        card_c = _get_hybrid_surface_color(self, "card", "normal")
        eff = self._resolveEffectiveMaterial()
        if base_c is not None and (eff in ("solid", "high_contrast") or base_c.alpha() > 0):
            props["background"] = _qcolor_to_qml_hex(base_c)
        if nav_c is not None and nav_c.alpha() > 0:
            props["surface"] = _qcolor_to_qml_hex(nav_c)
        elif card_c is not None and eff in ("solid", "high_contrast"):
            props["surface"] = _qcolor_to_qml_hex(card_c)
        props["material"] = eff

        # Update Bridge Style
        bridge = getattr(self, "bridge", None)
        if bridge:
            bridge.setStyle(props)

    def _initQml(self):
        # Ensure engines are created
        if not self.titleBarContainer.engine():
            print("ERROR: titleBarContainer engine is None")
        if not self.sidebarContainer.engine():
            print("ERROR: sidebarContainer engine is None")

        # Register Image Provider
        self.titleBarContainer.engine().addImageProvider(
            "FluentIcons", FluentIconImageProvider()
        )
        self.sidebarContainer.engine().addImageProvider(
            "FluentIcons", FluentIconImageProvider()
        )

        # Context Properties - MUST set on QQuickWidget.rootContext()
        titleCtx = self.titleBarContainer.rootContext()
        sideCtx = self.sidebarContainer.rootContext()

        print(
            f"DEBUG: Setting context properties. Bridge: {self.bridge}, StyleMap: {self.styleMap}"
        )

        titleCtx.setContextProperty("bridge", self.bridge)
        sideCtx.setContextProperty("bridge", self.bridge)
        sideCtx.setContextProperty("navItems", self.navigationItems)

        # Expose Style Map
        self._updateStyleMap()

        # Per-window bridge is already exposed via rootContext().setContextProperty("bridge", self.bridge).
        # Do NOT call qmlRegisterSingletonInstance here: registering a singleton after a QQmlEngine
        # exists triggers a Qt 6.12 Canvas/QObject assignment error in subsequent engines (e.g. Splash.qml)
        # and would bind a process-global singleton to only the first window's bridge.

        # self.titleBarContainer.rootContext().setContextProperty("ThemeMap", self.styleMap)
        # self.sidebarContainer.rootContext().setContextProperty("ThemeMap", self.styleMap)

        # Verify properties
        # print(f"DEBUG: Title Context Bridge: {titleCtx.contextProperty('bridge')}")

        # Load QML
        print(
            f"DEBUG: Loading QML from {HybridQml.TITLE_BAR.path} and {HybridQml.SIDE_NAV.path}"
        )
        self.titleBarContainer.setSource(QUrl(HybridQml.TITLE_BAR.path))
        self.sidebarContainer.setSource(QUrl(HybridQml.SIDE_NAV.path))

        # Check errors
        for error in self.titleBarContainer.errors():
            print(f"TitleBar Error: {error.toString()}")
        for error in self.sidebarContainer.errors():
            print(f"SideBar Error: {error.toString()}")

        # 6. Connect Signals
        self._connectSignals()

        # 7. Initial State
        self.resize(1000, 650)

        # Fix transparent background issues
        self.titleBarContainer.setAttribute(Qt.WA_TranslucentBackground)
        self.sidebarContainer.setAttribute(Qt.WA_TranslucentBackground)

        # Initial Theme
        if self.windowTitle():
            self.bridge.setWindowTitle(self.windowTitle())
        self._onThemeChanged()
        self._onWindowEffectChanged()

        qconfig.appRestartSig.connect(self._onWindowEffectChanged)

    def addSubInterface(self, interface, icon, text, position=None):
        """Add sub interface"""
        self.stackedWidget.addWidget(interface)
        interface.setObjectName(text)

        # Add to navItems
        # icon can be FluentIcon enum or string
        iconName = icon.value if hasattr(icon, "value") else icon
        itemPosition = self._normalizePosition(position)

        item = {
            "routeKey": text,
            "text": text,
            "icon": iconName,
            "position": itemPosition,
        }
        self.navigationItems.append(item)
        self.sidebarContainer.rootContext().setContextProperty(
            "navItems", self.navigationItems
        )
        if self.stackedWidget.count() == 1:
            self.stackedWidget.setCurrentWidget(interface)
            if self.bridge:
                self.bridge.functionWindowChanged.emit(text)
                self.bridge.setCurrentRoute(text)

    def _normalizePosition(self, position):
        if isinstance(position, NavigationItemPosition):
            if position == NavigationItemPosition.TOP:
                return "top"
            if position == NavigationItemPosition.BOTTOM:
                return "bottom"
            return "scroll"
        if isinstance(position, str):
            value = position.lower()
            if value in ("top", "scroll", "bottom"):
                return value
        return "scroll"

    def _isHoverMaxBtn(self):
        # Fix AttributeError in FramelessWindow
        return False

    def _connectSignals(self):
        # Window Controls
        self.bridge.windowMinimize.connect(self.showMinimized)
        self.bridge.windowMaximize.connect(self._toggleMaximized)
        self.bridge.windowClose.connect(self.close)

        # Theme Sync
        qconfig.themeChanged.connect(self._onThemeChanged)
        self.bridge.themeToggle.connect(self._toggleTheme)

        # Navigation
        self.bridge.menuClicked.connect(self._onMenuClicked)

        self.bridge.setTransitionDurationMs(600)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # Notify QML about maximize state change (e.g. via snap layout or double click)
        if getattr(self, "bridge", None):
            self.bridge.setIsMaximized(self.isMaximized())

    def _toggleMaximized(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        # State update is handled in resizeEvent, but good to be explicit
        if getattr(self, "bridge", None):
            self.bridge.maximizedChanged.emit(self.isMaximized())

    def _toggleTheme(self):
        if qconfig.theme == Theme.DARK:
            setTheme(Theme.LIGHT, save=False)
        else:
            setTheme(Theme.DARK, save=False)

    def _onThemeChanged(self):
        # Notify QML via Bridge
        isDark = isDarkTheme()
        themeName = "Dark" if isDark else "Light"
        # Update bridge theme property (triggers QML bindings)
        if getattr(self, "bridge", None):
            self.bridge.setTheme(themeName)

        # Coordinate material refresh through WindowMaterialController (never direct windowEffect calls)
        ctrl = self._hybridMaterialController()
        if ctrl is not None:
            ctrl.refresh()
            eff = self._syncBridgeMaterial(getattr(ctrl, "result", None))
        else:
            eff = self._syncBridgeMaterial()

        # Update Style Map
        self._updateStyleMap()

        # Update solid fallback widget background when not using translucent native backdrop
        if eff in ("solid", "high_contrast"):
            color = _get_hybrid_surface_color(self, "base", "normal")
            if color is None or color.alpha() == 0:
                color = QColor(32, 32, 32) if isDark else QColor(243, 243, 243)
            self.setBackgroundColor(color)

        QTimer.singleShot(0, self._refreshQmlSurfaces)

    def _onThemeChangedFinished(self):
        """Coordinate theme-finished refresh through WindowMaterialController."""
        ctrl = self._hybridMaterialController()
        if ctrl is not None:
            ctrl.refresh()
            self._syncBridgeMaterial(getattr(ctrl, "result", None))
        else:
            self._syncBridgeMaterial()
        self._updateStyleMap()
        QTimer.singleShot(0, self._refreshQmlSurfaces)

    def showEvent(self, e):
        ctrl = self._hybridMaterialController()
        if ctrl is not None:
            QWidget.showEvent(self, e)
            ctrl.refresh()
            self._syncBridgeMaterial(getattr(ctrl, "result", None))
            self.setRoundedCornersEnabled(True)
            QTimer.singleShot(0, self._refreshQmlSurfaces)
            return
        super().showEvent(e)

    def closeEvent(self, e):
        self._disconnectMaterialController()
        super().closeEvent(e)

    def _refreshQmlSurfaces(self):
        try:
            self.titleBarContainer.update()
            self.sidebarContainer.update()
        except Exception:
            try:
                self.titleBarContainer.repaint()
                self.sidebarContainer.repaint()
            except Exception:
                pass

    def _onWindowEffectChanged(self):
        """Refresh unified material policy without promoting legacy config to a per-window request.

        ``setWindowEffect`` remains the explicit per-window override API; legacy
        ``qconfig.windowEffect`` is only one input of MaterialPolicy and must not
        shadow global designTokens or override requests.
        """
        try:
            ctrl = self._hybridMaterialController()
            if ctrl is not None:
                ctrl.refresh()
                self._syncBridgeMaterial(getattr(ctrl, "result", None))
            else:
                self._syncBridgeMaterial()
            self._updateStyleMap()
            QTimer.singleShot(0, self._refreshQmlSurfaces)
        except Exception:
            pass

    def _onMenuClicked(self, routeKey):
        if routeKey == "toggle_sidebar":
            self.toggleSidebar()
            return

        # Switch Stacked Widget
        # Find widget by objectName (which we set to routeKey)
        for i in range(self.stackedWidget.count()):
            w = self.stackedWidget.widget(i)
            if w.objectName() == routeKey:
                self.stackedWidget.setCurrentWidget(w)
                if self.bridge:
                    self.bridge.functionWindowChanged.emit(routeKey)
                    self.bridge.setCurrentRoute(routeKey)
                break

    def toggleSidebar(self):
        current_width = self.sidebarContainer.width()
        new_width = 48 if current_width > 100 else 200
        self.sidebarContainer.setFixedWidth(new_width)
        if getattr(self, "bridge", None):
            self.bridge.sidebarExpandChanged.emit(new_width > 100)


class Widget(QWidget):
    def __init__(self, text, parent=None):
        super().__init__(parent=parent)
        layout = QVBoxLayout(self)
        label = QLabel(text, self)
        label.setAlignment(Qt.AlignCenter)
        layout.addWidget(label)
        self.setStyleSheet("QLabel { font-size: 24px; color: #555; }")


if __name__ == "__main__":
    import sys
    from fluentkit import Theme, qconfig

    # Enable high DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Set QML Style to Basic to allow customization
    from PySide6.QtQuickControls2 import QQuickStyle

    QQuickStyle.setStyle("Basic")

    app = QApplication(sys.argv)
    w = FluentHybridWindow()

    # Add sub interfaces with FluentIcon
    w.addSubInterface(Widget("Home Interface"), FluentIcon.HOME, "Home")
    w.addSubInterface(Widget("Music Interface"), FluentIcon.MUSIC, "Music")
    w.addSubInterface(Widget("Video Interface"), FluentIcon.VIDEO, "Video")
    w.addSubInterface(Widget("Folder Interface"), FluentIcon.FOLDER, "Files")
    w.addSubInterface(Widget("Settings Interface"), FluentIcon.SETTING, "Settings")

    w.setWindowTitle("Fluent Hybrid Window Demo")
    w.resize(1000, 700)
    w.show()

    sys.exit(app.exec())
