# coding:utf-8
from __future__ import annotations

import json
from typing import Optional, Union
from PySide6.QtCore import Slot, QUrl, Signal, QObject, Qt, QPoint, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QFileDialog, QApplication
from qfluentwidgets import RoundMenu, Action, FluentIcon as FIF
from qfluentwidgets.components.widgets import InfoBar, InfoBarPosition


from ...common.chart_resource import ChartResource
from ...common.config import isDarkTheme, qconfig
from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ..widgets.table_view import (
    _resolve_effective_material,
    _resolve_effects_allowed,
    _resolve_surface_color,
    _subscribe_surface,
)


def _normalize_canvas_qcolor(color: Optional[Union[QColor, str, Qt.GlobalColor]]) -> Optional[QColor]:
    if color is None:
        return None
    qc = QColor(color)
    return qc if qc.isValid() else None


def _build_echarts_theme_payload(
    widget: Optional[QWidget],
    *,
    custom_bg: Optional[QColor] = None,
) -> dict:
    """Build deterministic Fluent theme + CSS variable payload for ECharts WebEngine pages."""
    is_dark = bool(isDarkTheme())
    mat = _resolve_effective_material(widget)
    fx = bool(_resolve_effects_allowed(widget))

    if custom_bg is not None and custom_bg.isValid():
        canvas_bg = QColor(custom_bg)
    else:
        canvas_bg = QColor(_resolve_surface_color(widget, "data", "normal"))
        # Keep explicit opaque data canvas by default so charts stay crisp and export cleanly
        canvas_bg.setAlpha(255)

    card_bg = _resolve_surface_color(widget, "card", "normal")
    popup_bg = _resolve_surface_color(widget, "popup", "normal")
    text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=widget)
    text_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, widget=widget)
    border_default = semanticColor(SemanticColor.BORDER_DEFAULT, widget=widget)
    border_subtle = semanticColor(SemanticColor.BORDER_SUBTLE, widget=widget)
    accent = semanticColor(SemanticColor.ACCENT, widget=widget)

    canvas_css = "transparent" if canvas_bg.alpha() == 0 else colorToQss(canvas_bg)
    theme_name = "dark" if is_dark else "light"
    css_vars = {
        "--fluent-theme": theme_name,
        "--fluent-material": mat,
        "--fluent-effects-allowed": "1" if fx else "0",
        "--fluent-surface-data": canvas_css,
        "--fluent-surface-card": colorToQss(card_bg),
        "--fluent-surface-popup": colorToQss(popup_bg),
        "--fluent-text-primary": colorToQss(text_primary),
        "--fluent-text-secondary": colorToQss(text_secondary),
        "--fluent-border-default": colorToQss(border_default),
        "--fluent-border-subtle": colorToQss(border_subtle),
        "--fluent-accent": colorToQss(accent),
    }
    return {
        "theme": theme_name,
        "isDark": is_dark,
        "material": mat,
        "effectsAllowed": fx,
        "canvasBackground": canvas_css,
        "canvasColorHex": canvas_bg.name(QColor.NameFormat.HexArgb if canvas_bg.alpha() < 255 else QColor.NameFormat.HexRgb),
        "customBackground": custom_bg is not None,
        "cssVars": css_vars,
    }


def _build_echarts_theme_js(payload: dict) -> str:
    """Return JS snippet applying CSS variables, canvas background, and theme change event."""
    data_json = json.dumps(payload, ensure_ascii=False)
    return (
        "(function(p){"
        "try{"
        "var r=document.documentElement;"
        "if(r){"
        "r.dataset.theme=p.theme;"
        "r.dataset.fluentMaterial=p.material;"
        "var vars=p.cssVars||{};"
        "for(var k in vars){if(Object.prototype.hasOwnProperty.call(vars,k)){r.style.setProperty(k,vars[k]);}}"
        "r.style.backgroundColor=p.canvasBackground;"
        "}"
        "if(document.body){document.body.style.backgroundColor=p.canvasBackground;}"
        "window.__fluentThemePayload=p;"
        "var ev=new CustomEvent('fluent-theme-change',{detail:p});"
        "window.dispatchEvent(ev);"
        "document.dispatchEvent(new CustomEvent('fluent-theme-change',{detail:p}));"
        "if(typeof window.onFluentThemeChanged==='function'){window.onFluentThemeChanged(p);}"
        "}catch(e){}"
        f"}})({data_json});"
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
    # Define dummy classes to avoid NameError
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

class EChartsWidget(FramelessWebEngineView):
    """ ECharts widget """
    
    chartClicked = Signal(dict)
    pageReloaded = Signal()  # 添加页面重新加载信号
    themeSynced = Signal(dict)  # Web CSS 变量与主题事件同步信号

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

        # 启用自定义右键菜单
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._showContextMenu)

        # 安装事件过滤器来拦截右键事件
        self.installEventFilter(self)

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

        # Debug loading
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

    def closeEvent(self, e):
        if self._themeSignalConnected:
            try:
                qconfig.themeChangedFinished.disconnect(self.syncTheme)
            except Exception:
                pass
            self._themeSignalConnected = False
        super().closeEvent(e)

    def _onLoadFinished(self, ok):
        if not ok:
            print("Failed to load ECharts HTML")
        else:
            self.isLoaded = True
            print("ECharts HTML loaded successfully")

            # Push Fluent CSS variables & theme event before rendering options
            self.syncTheme()

            # 发出页面重新加载信号，让测试应用重新初始化图表
            self.pageReloaded.emit()

            # Trigger initial resize
            self.resizeEvent(None)
            # Apply cached option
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

    def eventFilter(self, obj, event):
        """ 事件过滤器：拦截右键事件 """
        if obj is self:
            if event.type() == QEvent.Type.MouseButtonPress:
                if event.button() == Qt.MouseButton.RightButton:
                    print("[EChartsWidget] RightButtonPress intercepted at:", event.pos())
                    self._showContextMenu(event.pos())
                    return True  # 拦截事件，阻止默认菜单
            elif event.type() == QEvent.Type.ContextMenu:
                print("[EChartsWidget] ContextMenu event intercepted at:", event.pos())
                self._showContextMenu(event.pos())
                return True  # 拦截事件，阻止默认菜单
        return super().eventFilter(obj, event)

    def contextMenuEvent(self, event):
        """ 重写 contextMenuEvent 以显示自定义菜单 """
        print("[EChartsWidget] contextMenuEvent triggered at:", event.pos())
        # 显示自定义菜单
        self._showContextMenu(event.pos())
        # 阻止默认菜单
        event.accept()

    def _onContextMenuRequested(self, request):
        """ QtWebEngine 要弹出菜单前触发，我们用它来显示自定义菜单 """
        print("[EChartsWidget] contextMenuRequested triggered")
        # 拒绝默认菜单
        try:
            request.reject()
        except Exception:
            try:
                request.setAccepted(False)
            except Exception:
                pass

        # 获取鼠标位置并显示自定义菜单
        pos = request.position() if hasattr(request, 'position') else QPoint(0, 0)
        self._showContextMenu(pos)
    
    def _showContextMenu(self, pos):
        """ 显示自定义右键菜单 """
        print("[EChartsWidget] _showContextMenu called at pos:", pos)
        menu = RoundMenu(parent=self)

        # Reload
        reloadAction = Action(FIF.SYNC, self.tr("Reload"), triggered=self._reload)
        menu.addAction(reloadAction)

        # Save page
        savePageAction = Action(FIF.SAVE, self.tr("Save page"), triggered=self._savePage)
        menu.addAction(savePageAction)

        # Save image
        saveImageAction = Action(FIF.SAVE_AS, self.tr("Save image"), triggered=self._saveImage)
        menu.addAction(saveImageAction)

        # Copy image
        copyImageAction = Action(FIF.COPY, self.tr("Copy image"), triggered=self._copyImage)
        menu.addAction(copyImageAction)

        global_pos = self.mapToGlobal(pos)
        menu.exec(global_pos)

    def _reload(self):
        """ 重新加载页面 """
        # 简单重新加载页面，不尝试恢复配置以避免与测试应用冲突
        self.setUrl(QUrl(ChartResource.ECHARTS_HTML.path()))

    def _savePage(self):
        """ 保存页面为 HTML """
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Save Page"),
            "echarts_page.html",
            "HTML Files (*.html);;All Files (*)"
        )
        if file_path:
            try:
                self.page().save(file_path)
                InfoBar.success(
                    title=self.tr("Success"),
                    content=self.tr("Page saved successfully"),
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
            except Exception as e:
                InfoBar.error(
                    title=self.tr("Error"),
                    content=self.tr("Failed to save page: {}").format(str(e)),
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=5000,
                    parent=self
                )

    def _saveImage(self):
        """ 保存图表截图 """
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Save Image"),
            "echarts_chart.png",
            "PNG Files (*.png);;JPEG Files (*.jpg);;All Files (*)"
        )
        if file_path:
            try:
                pixmap = self.grab()
                pixmap.save(file_path)
                InfoBar.success(
                    title=self.tr("Success"),
                    content=self.tr("Image saved successfully"),
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
            except Exception as e:
                InfoBar.error(
                    title=self.tr("Error"),
                    content=self.tr("Failed to save image: {}").format(str(e)),
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=5000,
                    parent=self
                )

    def _copyImage(self):
        """ 复制图表截图到剪贴板 """
        try:
            pixmap = self.grab()
            QApplication.clipboard().setPixmap(pixmap)
            InfoBar.success(
                title=self.tr("Success"),
                content=self.tr("Image copied to clipboard"),
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
        except Exception as e:
            InfoBar.error(
                title=self.tr("Error"),
                content=self.tr("Failed to copy image: {}").format(str(e)),
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=5000,
                parent=self
            )
    
    def pushData(self, data: np.ndarray, seriesIndex: int = 0):
        """ push numpy data to chart 
        
        Parameters
        ----------
        data: np.ndarray
            the data to push
            
        seriesIndex: int
            the index of series to update
        """
        if not WEBENGINE_AVAILABLE:
            return

        try:
            import numpy as np
        except ImportError:
            np = None
        if np is not None and isinstance(data, np.ndarray):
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
