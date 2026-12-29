# coding:utf-8
import json
from typing import Optional, Union
import weakref
import numpy as np
from PySide6.QtCore import Slot, QUrl, Signal, QObject, Qt, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QMenu

from ...common.chart_resource import ChartResource
from ...common.config import qconfig
from ..widgets._m3_utils import isQtValid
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


_BLOCKED_MOUSE_EVENTS = (
    QEvent.Type.MouseButtonPress,
    QEvent.Type.MouseButtonRelease,
    QEvent.Type.MouseButtonDblClick,
)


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
        self._filteredWidgets: weakref.WeakSet[QObject] = weakref.WeakSet()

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

        # 仅在当前视图及其内部渲染子控件上安装局部事件过滤器。
        # 注意：禁止在 QApplication 上安装 Python eventFilter，否则 PySide6/Shiboken
        # 会在 C++ 通知链路中包装 Chromium 内部延迟创建/销毁的原生对象而触发 SIGSEGV。
        self._installLocalContextMenuFilter(self, setPolicy=False)
        self._installSubtreeContextMenuFilters()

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
        if WEBENGINE_AVAILABLE:
            self._installSubtreeContextMenuFilters()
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

        # 给内部子控件及 focusProxy 安装局部事件过滤器
        self._installSubtreeContextMenuFilters()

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

    def _ownsWidget(self, widget) -> bool:
        if not isQtValid(self) or not isQtValid(widget) or not isinstance(widget, QWidget):
            return False
        if widget is self:
            return True
        try:
            return bool(self.isAncestorOf(widget))
        except RuntimeError:
            return False

    def _installLocalContextMenuFilter(self, widget, *, setPolicy: bool = True) -> None:
        if not self._ownsWidget(widget):
            return
        if widget in self._filteredWidgets:
            return
        try:
            if setPolicy:
                widget.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            widget.installEventFilter(self)
            self._filteredWidgets.add(widget)
        except Exception:
            return
        try:
            proxy = widget.focusProxy()
        except Exception:
            proxy = None
        if proxy is not None and proxy is not widget and self._ownsWidget(proxy):
            self._installLocalContextMenuFilter(proxy, setPolicy=True)

    def _installSubtreeContextMenuFilters(self) -> None:
        if not isQtValid(self):
            return
        self._installLocalContextMenuFilter(self, setPolicy=False)
        try:
            children = self.findChildren(QWidget)
        except Exception:
            return
        for w in children:
            self._installLocalContextMenuFilter(w, setPolicy=True)

    def _removeLocalContextMenuFilters(self) -> None:
        widgets = list(self._filteredWidgets)
        self._filteredWidgets.clear()
        if not isQtValid(self):
            return
        for w in widgets:
            if isQtValid(w):
                try:
                    w.removeEventFilter(self)
                except Exception:
                    pass

    def contextMenuEvent(self, event):
        event.accept()

    def eventFilter(self, obj, event):
        if event is None or not isQtValid(self):
            return False

        try:
            et = event.type()
        except RuntimeError:
            return False

        if et == QEvent.Type.ChildPolished:
            try:
                child = event.child()
            except RuntimeError:
                child = None
            if child is not None and self._ownsWidget(child):
                self._installLocalContextMenuFilter(child, setPolicy=True)
            return super().eventFilter(obj, event)

        if et == QEvent.Type.ContextMenu:
            if self._ownsWidget(obj):
                return True
            return super().eventFilter(obj, event)

        if et in _BLOCKED_MOUSE_EVENTS:
            try:
                if event.button() == Qt.MouseButton.RightButton and self._ownsWidget(obj):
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
        self._removeLocalContextMenuFilters()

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
