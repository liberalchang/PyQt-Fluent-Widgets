# coding:utf-8
import json
from typing import Optional, Union
import numpy as np
from PySide6.QtCore import Slot, QUrl, Signal, QObject, Qt, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QMenu, QApplication

from ...common.chart_resource import ChartResource
from ...common.config import qconfig
from ..widgets.table_view import _resolve_surface_color, _subscribe_surface
from .echarts_widget import (
    _build_echarts_theme_js,
    _build_echarts_theme_payload,
    _normalize_canvas_qcolor,
)

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
    from qframelesswindow_liber.webengine import FramelessWebEngineView
    from PySide6.QtWebChannel import QWebChannel
    WEBENGINE_AVAILABLE = True
except ImportError as e:
    WEBENGINE_AVAILABLE = False
    IMPORT_ERROR = str(e)

    class QWebEngineView(QWidget):
        pass

    class QWebEnginePage(QObject):
        pass

    class QWebChannel(QObject):
        pass


class ChartBridge(QObject):
    """ Bridge between Python and JavaScript """

    @Slot(str)
    def print(self, msg):
        """ print message from javascript """
        print(f"JS: {msg}")

    @Slot(str)
    def onChartClick(self, params):
        """ chart click event """
        try:
            data = json.loads(params)
            self.parent().chartClicked.emit(data)
        except Exception as e:
            print(f"Error parsing click data: {e}")


class _NoContextMenuPage(QWebEnginePage):
    """ 禁用 WebEngine 右键菜单的页面 """

    def contextMenuEvent(self, event):
        # 直接吞掉右键菜单事件
        event.accept()

    def createStandardContextMenu(self):
        # 返回空菜单，避免 Chromium 弹出默认菜单
        return QMenu()


class _GlobalContextMenuBlocker(QObject):
    """ 全局事件过滤器：只屏蔽 EChartsWidget 内部对象触发的右键菜单 """

    def __init__(self, owner: QObject):
        super().__init__(owner)
        self._owner = owner

    def _belongsToOwner(self, obj: QObject) -> bool:
        o = obj
        while o is not None:
            if o is self._owner:
                return True
            o = o.parent()
        return False

    def eventFilter(self, obj, event):
        if self._owner is None:
            return False

        if not self._belongsToOwner(obj):
            return False

        et = event.type()
        if et == QEvent.Type.ContextMenu:
            return True

        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick):
            try:
                if event.button() == Qt.MouseButton.RightButton:
                    return True
            except Exception:
                return False

        return False


class EChartsWidgetStrict(FramelessWebEngineView):
    """ ECharts widget（严格禁用右键菜单版） """

    chartClicked = Signal(dict)
    themeSynced = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._customCanvasBg: Optional[QColor] = None
        self._lastThemePayload: dict = {}
        self.isLoaded = False
        self._cachedOption = None
        self._themeSignalConnected = False

        if not WEBENGINE_AVAILABLE:
            layout = QVBoxLayout(self)
            layout.addWidget(QLabel(f"Error: PySide6-WebEngine not available.\n{IMPORT_ERROR}", self))
            print(f"Error: PySide6-WebEngine not available. {IMPORT_ERROR}")
            _subscribe_surface(self, self.syncTheme)
            self.syncTheme()
            return

        # 强制走 Qt 的自定义右键菜单策略，避免默认菜单弹出
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda _: None)

        # 安装事件过滤器，吞掉右键相关事件（WebEngine 内部子控件也会触发菜单）
        self.installEventFilter(self)

        # 安装全局事件过滤器，覆盖 QtWebEngine 内部非 QWidget 对象/延迟创建对象
        app = QApplication.instance()
        self._globalContextMenuBlocker = None
        if app is not None:
            self._globalContextMenuBlocker = _GlobalContextMenuBlocker(self)
            app.installEventFilter(self._globalContextMenuBlocker)

        # 额外设置自定义 Page
        self.setPage(_NoContextMenuPage(self))

        # 设置 page 禁用策略（不同版本写法可能不同）
        pagePolicy = getattr(QWebEnginePage, 'NoContextMenu', None)
        if pagePolicy is None:
            try:
                pagePolicy = QWebEnginePage.ContextMenuPolicy.NoContextMenu
            except Exception:
                pagePolicy = None

        if pagePolicy is not None:
            try:
                self.page().setContextMenuPolicy(pagePolicy)
            except Exception:
                pass

        # Qt6 WebEngine: 在弹出菜单前会发出 contextMenuRequested，直接 reject
        try:
            self.page().contextMenuRequested.connect(self._onContextMenuRequested)
        except Exception:
            pass

        self.bridge = ChartBridge(self)
        self.channel = QWebChannel(self.page())
        self.page().setWebChannel(self.channel)

        # Register the bridge object
        self.channel.registerObject("bridge", self.bridge)

        # Load HTML
        self.setUrl(QUrl(ChartResource.ECHARTS_HTML.path()))

        # Apply explicit opaque data canvas background & theme payload
        _subscribe_surface(self, self.syncTheme)
        qconfig.themeChangedFinished.connect(self.syncTheme)
        self._themeSignalConnected = True
        self.syncTheme()

        self.loadFinished.connect(self._onLoadFinished)

    def setCanvasBackgroundColor(self, color: Optional[Union[QColor, str, Qt.GlobalColor]]):
        """Set explicit business canvas background color, or None to follow Fluent data surface."""
        self._customCanvasBg = _normalize_canvas_qcolor(color)
        self.syncTheme()

    def canvasBackgroundColor(self) -> QColor:
        """Return effective canvas background QColor."""
        if self._customCanvasBg is not None and self._customCanvasBg.isValid():
            return QColor(self._customCanvasBg)
        c = QColor(_resolve_surface_color(self, "data", "normal"))
        c.setAlpha(255)
        return c

    def themePayload(self) -> dict:
        """Return latest resolved CSS variable & theme event payload."""
        if not self._lastThemePayload:
            return _build_echarts_theme_payload(self, custom_bg=self._customCanvasBg)
        return dict(self._lastThemePayload)

    def syncTheme(self) -> dict:
        """Sync Fluent CSS variables, opaque canvas background, and Web theme event."""
        payload = _build_echarts_theme_payload(self, custom_bg=self._customCanvasBg)
        self._lastThemePayload = payload
        bg_color = self.canvasBackgroundColor()
        if WEBENGINE_AVAILABLE and hasattr(self, "page") and self.page() is not None:
            try:
                self.page().setBackgroundColor(bg_color)
            except Exception:
                pass
            if self.isLoaded:
                try:
                    self.page().runJavaScript(_build_echarts_theme_js(payload))
                except Exception:
                    pass
        self.themeSynced.emit(dict(payload))
        return payload

    def showEvent(self, e):
        super().showEvent(e)
        _subscribe_surface(self, self.syncTheme)
        self.syncTheme()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e is not None and e.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if e.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self.syncTheme)
            self.syncTheme()

    def _onLoadFinished(self, ok):
        if not ok:
            print("Failed to load ECharts HTML")
            return

        self.isLoaded = True
        print("ECharts HTML loaded successfully")

        self.syncTheme()

        # 页面加载完成后从 JS 层面禁用右键菜单
        self.page().runJavaScript(
            "document.addEventListener('contextmenu', function(e){e.preventDefault(); return false;}, true);"
        )
        self.page().runJavaScript(
            "window.oncontextmenu = function(e){ if(e){ e.preventDefault(); } return false; };"
        )

        # 给内部子控件也安装事件过滤器
        for w in self.findChildren(QWidget):
            try:
                w.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
                w.installEventFilter(self)
            except Exception:
                pass

        self.resizeEvent(None)

        if self._cachedOption:
            self.setOption(self._cachedOption)
            self._cachedOption = None

    def setOption(self, option: dict):
        """ set chart option """
        if not WEBENGINE_AVAILABLE:
            return

        if not self.isLoaded:
            self._cachedOption = option
            return

        self.page().runJavaScript(f"setOption({json.dumps(option)})")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not WEBENGINE_AVAILABLE or not self.isLoaded:
            return
        self.page().runJavaScript("resize()")

    def _onContextMenuRequested(self, request):
        try:
            request.reject()
        except Exception:
            try:
                request.setAccepted(False)
            except Exception:
                pass

    def contextMenuEvent(self, event):
        event.accept()

    def eventFilter(self, obj, event):
        et = event.type()
        if et == QEvent.Type.ContextMenu:
            return True

        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick):
            try:
                if event.button() == Qt.MouseButton.RightButton:
                    return True
            except Exception:
                pass

        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        if getattr(self, "_themeSignalConnected", False):
            try:
                qconfig.themeChangedFinished.disconnect(self.syncTheme)
            except Exception:
                pass
            self._themeSignalConnected = False
        app = QApplication.instance()
        if app is not None and getattr(self, '_globalContextMenuBlocker', None) is not None:
            try:
                app.removeEventFilter(self._globalContextMenuBlocker)
            except Exception:
                pass

        return super().closeEvent(event)

    def pushData(self, data: np.ndarray, seriesIndex: int = 0):
        """ push numpy data to chart """
        if not WEBENGINE_AVAILABLE:
            return

        if isinstance(data, np.ndarray):
            data = data.tolist()

        option = {
            'series': [
                {
                    'data': data
                }
            ]
        }

        if seriesIndex > 0:
            series = [None] * seriesIndex
            series.append({'data': data})
            option['series'] = series

        self.setOption(option)
