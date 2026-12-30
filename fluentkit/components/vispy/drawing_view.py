# coding: utf-8
from typing import Optional, Tuple, Union
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, 
                               QFrame)
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QColor, QPainter

from ...common.config import Theme, qconfig
from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ...common.icon import FluentIcon, DrawIcon
from ...common.style_sheet import StyleSheetBase, setStyleSheet, isDarkTheme

from ...components.widgets.label import CaptionLabel
from ...components.widgets.spin_box import DoubleSpinBox
from ...components.widgets.button import PushButton, ToolButton
from ...components.widgets.check_box import CheckBox
from ...components.dialog_box.color_dialog import ColorDialog

from .drawing import InteractiveDrawingWidget, InteractionMode, StyleData
from .drawing.color_utils import normalize_legacy_color, rgba_to_qcolor, qcolor_to_rgba
from .vispy_canvas import _normalize_opaque_hex, _resolve_opaque_canvas_hex
from ...components.widgets import VerticalToolPanel
from ...components.widgets.table_view import (
    _resolve_effective_material,
    _resolve_surface_color,
    _subscribe_surface,
)


class _DrawingConfigStyleSheet(StyleSheetBase):
    """配置面板与分隔线主题样式表"""

    def path(self, theme=Theme.AUTO):
        return ""

    def content(self, theme=Theme.AUTO):
        theme = qconfig.theme if theme == Theme.AUTO else theme
        if theme == Theme.DARK:
            return """
                ConfigPanel {
                    background-color: rgba(39, 39, 39, 0.92);
                    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
                }
                ConfigPanel:disabled {
                    background-color: rgba(32, 32, 32, 0.9);
                }
                QFrame#drawingSeparator {
                    border: 1px solid rgba(255, 255, 255, 0.15);
                }
                ConfigPanel QWidget:focus {
                    border: 1px solid --ThemeColorPrimary;
                }
            """
        return """
            ConfigPanel {
                background-color: rgba(255, 255, 255, 0.9);
                border-bottom: 1px solid rgba(0, 0, 0, 0.1);
            }
            ConfigPanel:disabled {
                background-color: rgba(245, 245, 245, 0.9);
            }
            QFrame#drawingSeparator {
                border: 1px solid rgba(0, 0, 0, 0.1);
            }
            ConfigPanel QWidget:focus {
                border: 1px solid --ThemeColorPrimary;
            }
        """


class _DrawingSeparatorStyleSheet(StyleSheetBase):
    """独立属性组分隔线主题样式表"""

    def path(self, theme=Theme.AUTO):
        return ""

    def content(self, theme=Theme.AUTO):
        theme = qconfig.theme if theme == Theme.AUTO else theme
        if theme == Theme.DARK:
            return "QFrame#drawingSeparator { border: 1px solid rgba(255, 255, 255, 0.15); }"
        return "QFrame#drawingSeparator { border: 1px solid rgba(0, 0, 0, 0.1); }"


_drawing_config_style_sheet = _DrawingConfigStyleSheet()
_drawing_separator_style_sheet = _DrawingSeparatorStyleSheet()

class ColorPickerButton(PushButton):
    """颜色选择按钮（内部 sRGB 直通 Alpha 浮点 RGBA，支持透明度编辑与棋盘底预览）"""
    colorChanged = Signal(object)
    
    def __init__(self, color: tuple = (255, 255, 255, 255), parent=None, enableAlpha: bool = True):
        super().__init__(parent=parent)
        self.setFixedSize(60, 24)
        self._enableAlpha = bool(enableAlpha)
        self._rgba = normalize_legacy_color(color)
        self._color = rgba_to_qcolor(self._rgba)
        self.clicked.connect(self._showColorDialog)
        
    def setColor(self, color):
        self._rgba = normalize_legacy_color(color)
        self._color = rgba_to_qcolor(self._rgba)
        self.update()
        
    def getColor(self) -> Tuple[float, float, float, float]:
        return tuple(self._rgba)
        
    def _showColorDialog(self):
        orig_rgba = self._rgba
        orig_qcolor = rgba_to_qcolor(orig_rgba)
        dlg = ColorDialog(orig_qcolor, "选择颜色", self.window(), enableAlpha=self._enableAlpha)
        if dlg.exec():
            new_qcolor = dlg.color
            # 若用户未修改颜色直接确定，保留原始浮点 RGBA（避免重复量化与 Alpha 丢失）
            if (
                new_qcolor.rgba() == orig_qcolor.rgba()
                and new_qcolor.alpha() == orig_qcolor.alpha()
            ):
                return
            self._rgba = qcolor_to_rgba(new_qcolor)
            self._color = rgba_to_qcolor(self._rgba)
            self.colorChanged.emit(self.getColor())
            self.update()
            
    def paintEvent(self, e):
        super().paintEvent(e)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        rect = self.rect().adjusted(6, 6, -6, -6)
        # 棋盘格底纹，直观展示半透明色块
        if self._color.alphaF() < 0.999:
            painter.save()
            from PySide6.QtGui import QPainterPath
            clip = QPainterPath()
            clip.addRoundedRect(rect, 4, 4)
            painter.setClipPath(clip)
            cell = 4
            for y in range(rect.top(), rect.bottom() + 1, cell):
                for x in range(rect.left(), rect.right() + 1, cell):
                    even = (((x - rect.left()) // cell) + ((y - rect.top()) // cell)) % 2 == 0
                    painter.fillRect(x, y, cell, cell, QColor(226, 232, 240) if even else QColor(255, 255, 255))
            painter.restore()
        painter.setBrush(self._color)
        painter.setPen(QColor(0, 0, 0, 28))
        painter.drawRoundedRect(rect, 4, 4)

class PropertyGroup(QWidget):
    """属性组控件"""
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(10, 0, 10, 0)
        self.layout.setSpacing(12)
        
    def addWidget(self, widget):
        self.layout.addWidget(widget)
        
    def addLabel(self, text: str):
        label = CaptionLabel(text, self)
        self.layout.addWidget(label)
        return label
        
    def addSeparator(self):
        line = QFrame(self)
        line.setObjectName("drawingSeparator")
        line.setFrameShape(QFrame.VLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setFixedHeight(16)
        setStyleSheet(line, _drawing_separator_style_sheet)
        self.layout.addWidget(line)

class ConfigPanel(QWidget):
    """顶部配置面板"""
    styleChanged = Signal(StyleData)
    handlesChanged = Signal(bool)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(50)
        self.setAttribute(Qt.WA_StyledBackground, True)
        setStyleSheet(self, _drawing_config_style_sheet)
        
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(16, 0, 16, 0)
        
        self.stack = QStackedWidget(self)
        self.layout.addWidget(self.stack)
        
        # 当前样式数据
        self._currentStyle = StyleData()
        
        # 初始化页面
        self._initPages()
        _subscribe_surface(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def _applySurfaceTokens(self):
        try:
            hc = _resolve_effective_material(self) == "high_contrast"
            if not hc:
                setStyleSheet(self, _drawing_config_style_sheet)
                return
            bg = colorToQss(_resolve_surface_color(self, "card", "normal"))
            dis_bg = colorToQss(_resolve_surface_color(self, "card", "disabled"))
            border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
            focus = colorToQss(semanticColor(SemanticColor.FOCUS_RING, widget=self))
            self.setStyleSheet(
                f"""
                ConfigPanel {{
                    background-color: {bg};
                    border-bottom: 2px solid {border};
                }}
                ConfigPanel:disabled {{
                    background-color: {dis_bg};
                }}
                QFrame#drawingSeparator {{
                    border: 1px solid {border};
                }}
                ConfigPanel QWidget:focus {{
                    border: 2px solid {focus};
                }}
                """
            )
        except RuntimeError:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is not None and event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applySurfaceTokens)
            self._applySurfaceTokens()
        
    def _initPages(self):
        # 1. 光标/移动模式页面
        self.defaultPage = self._createInfoPage("光标模式", DrawIcon.CURSOR)
        self.movePage = self._createInfoPage("移动模式", DrawIcon.MOVE)
        
        # 2. 点页面
        self.pointPage = self._createPointPage()
        
        # 3. 线条页面
        self.linePage = self._createLinePage()
        
        # 4. 形状页面 (矩形/圆/多边形)
        self.shapePage = self._createShapePage()
        
        self.stack.addWidget(self.defaultPage) # 0
        self.stack.addWidget(self.movePage)    # 1
        self.stack.addWidget(self.pointPage)   # 2
        self.stack.addWidget(self.linePage)    # 3
        self.stack.addWidget(self.shapePage)   # 4
        
    def _createInfoPage(self, text, icon):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setAlignment(Qt.AlignLeft)
        
        btn = ToolButton(icon, widget)
        btn.setFixedSize(32, 32)
        
        label = CaptionLabel(text, widget)
        
        layout.addWidget(btn)
        layout.addWidget(label)
        return widget
        
    def _createPointPage(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setAlignment(Qt.AlignLeft)
        layout.setSpacing(16)
        
        # 图标
        iconBtn = ToolButton(FluentIcon.BRUSH, widget)
        layout.addWidget(iconBtn)
        
        # 描边属性
        layout.addWidget(CaptionLabel("描边:", widget))
        self.pointStrokeColor = ColorPickerButton((255, 255, 255), widget)
        self.pointStrokeWidth = DoubleSpinBox(widget)
        self.pointStrokeWidth.setRange(0, 20)
        self.pointStrokeWidth.setValue(0)
        layout.addWidget(self.pointStrokeColor)
        layout.addWidget(self.pointStrokeWidth)
        
        # 分隔
        self._addSep(layout)
        
        # 大小属性
        layout.addWidget(CaptionLabel("点大小:", widget))
        self.pointSize = DoubleSpinBox(widget)
        self.pointSize.setRange(1, 100)
        self.pointSize.setValue(5)
        layout.addWidget(self.pointSize)
        
        # 分隔
        self._addSep(layout)
        
        # 填充属性
        layout.addWidget(CaptionLabel("点颜色:", widget))
        self.pointFillColor = ColorPickerButton((255, 0, 0), widget)
        layout.addWidget(self.pointFillColor)
        
        # 连接信号
        self.pointStrokeColor.colorChanged.connect(self._onStyleChanged)
        self.pointStrokeWidth.valueChanged.connect(self._onStyleChanged)
        self.pointSize.valueChanged.connect(self._onStyleChanged)
        self.pointFillColor.colorChanged.connect(self._onStyleChanged)
        
        return widget

    def _createLinePage(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setAlignment(Qt.AlignLeft)
        layout.setSpacing(16)
        
        iconBtn = ToolButton(FluentIcon.EDIT, widget)
        layout.addWidget(iconBtn)
        
        # 线条属性
        layout.addWidget(CaptionLabel("线条:", widget))
        self.lineColor = ColorPickerButton((255, 255, 255), widget)
        self.lineWidth = DoubleSpinBox(widget)
        self.lineWidth.setRange(1, 20)
        self.lineWidth.setValue(2)
        layout.addWidget(self.lineColor)
        layout.addWidget(self.lineWidth)

        self._addSep(layout)

        # 端点选项
        self.lineHandles = CheckBox("添加端点", widget)
        layout.addWidget(self.lineHandles)
        
        self.lineColor.colorChanged.connect(self._onStyleChanged)
        self.lineWidth.valueChanged.connect(self._onStyleChanged)
        self.lineHandles.stateChanged.connect(self._onHandlesChanged)
        
        return widget
        
    def _createShapePage(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setAlignment(Qt.AlignLeft)
        layout.setSpacing(16)
        
        iconBtn = ToolButton(FluentIcon.TILES, widget)
        layout.addWidget(iconBtn)
        
        # 描边
        layout.addWidget(CaptionLabel("描边:", widget))
        self.shapeStrokeColor = ColorPickerButton((255, 255, 255), widget)
        self.shapeStrokeWidth = DoubleSpinBox(widget)
        self.shapeStrokeWidth.setRange(0, 20)
        self.shapeStrokeWidth.setValue(1)
        layout.addWidget(self.shapeStrokeColor)
        layout.addWidget(self.shapeStrokeWidth)
        
        self._addSep(layout)
        
        # 填充
        layout.addWidget(CaptionLabel("填充:", widget))
        self.shapeFillColor = ColorPickerButton((100, 100, 100, 100), widget)
        layout.addWidget(self.shapeFillColor)

        self._addSep(layout)

        # 端点选项
        self.shapeHandles = CheckBox("添加端点", widget)
        layout.addWidget(self.shapeHandles)
        
        self.shapeStrokeColor.colorChanged.connect(self._onStyleChanged)
        self.shapeStrokeWidth.valueChanged.connect(self._onStyleChanged)
        self.shapeFillColor.colorChanged.connect(self._onStyleChanged)
        self.shapeHandles.stateChanged.connect(self._onHandlesChanged)
        
        return widget
        
    def _addSep(self, layout):
        line = QFrame()
        line.setObjectName("drawingSeparator")
        line.setFrameShape(QFrame.VLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setFixedHeight(16)
        setStyleSheet(line, _drawing_separator_style_sheet)
        layout.addWidget(line)
        
    def setStyleData(self, style: StyleData):
        self._currentStyle = style
        # 更新UI不触发信号
        self.blockSignals(True)
        
        # Point
        self.pointStrokeColor.setColor(style.borderColor)
        self.pointStrokeWidth.setValue(style.borderWidth)
        self.pointFillColor.setColor(style.fillColor) # Point Face -> Fill
        self.pointSize.setValue(style.pointSize)
        
        # Line
        self.lineColor.setColor(style.lineColor)
        self.lineWidth.setValue(style.lineWidth)
        
        # Shape
        self.shapeStrokeColor.setColor(style.borderColor)
        self.shapeStrokeWidth.setValue(style.borderWidth)
        self.shapeFillColor.setColor(style.fillColor)
        
        self.blockSignals(False)
        
    def updatePageIcon(self, index, icon):
        """更新指定页面的图标"""
        target_page = None
        if index == 0:
            target_page = self.defaultPage
        elif index == 1:
            target_page = self.movePage
        elif index == 2:
            target_page = self.pointPage
        elif index == 3:
            target_page = self.linePage
        elif index == 4:
            target_page = self.shapePage
            
        if target_page:
            layout = target_page.layout()
            # 假设第一个控件总是图标按钮
            item = layout.itemAt(0)
            if item and item.widget():
                item.widget().setIcon(icon)
        
    def _getStyleForIndex(self, idx):
        """根据页面索引获取样式数据"""
        style = StyleData()
        
        if idx == 2: # Point
            style.borderColor = self.pointStrokeColor.getColor()
            style.borderWidth = self.pointStrokeWidth.value()
            style.fillColor = self.pointFillColor.getColor()
            style.showBorder = style.borderWidth > 0
            style.pointSize = self.pointSize.value()
            
        elif idx == 3: # Line
            style.lineColor = self.lineColor.getColor()
            style.lineWidth = self.lineWidth.value()
            
        elif idx == 4: # Shape
            style.borderColor = self.shapeStrokeColor.getColor()
            style.borderWidth = self.shapeStrokeWidth.value()
            style.fillColor = self.shapeFillColor.getColor()
            style.showBorder = style.borderWidth > 0
            
        return style

    def _onStyleChanged(self):
        # 从当前显示的页面收集数据
        # 使用新的StyleData实例，避免不同工具间的样式污染
        idx = self.stack.currentIndex()
        style = self._getStyleForIndex(idx)
        self._currentStyle = style
        self.styleChanged.emit(style)

    def forceUpdateStyle(self, idx):
        """强制更新指定页面的样式"""
        style = self._getStyleForIndex(idx)
        self._currentStyle = style
        self.styleChanged.emit(style)

    def _onHandlesChanged(self, state):
        checked = (state == Qt.CheckState.Checked.value) if isinstance(state, int) else (state == Qt.Checked)
        # Keep both checkboxes synchronized with the single editor handle toggle
        for cb in (getattr(self, 'lineHandles', None), getattr(self, 'shapeHandles', None)):
            if cb is not None and cb.isChecked() != checked:
                cb.blockSignals(True)
                cb.setChecked(checked)
                cb.blockSignals(False)
        self.handlesChanged.emit(checked)

    def setHandlesState(self, enabled: bool):
        checked = bool(enabled)
        for cb in (getattr(self, 'lineHandles', None), getattr(self, 'shapeHandles', None)):
            if cb is not None and cb.isChecked() != checked:
                cb.blockSignals(True)
                cb.setChecked(checked)
                cb.blockSignals(False)
        
    def getHandlesState(self):
        idx = self.stack.currentIndex()
        if idx == 3: # Line
            return self.lineHandles.isChecked()
        elif idx == 4: # Shape
            return self.shapeHandles.isChecked()
        return False


class DrawingView(QWidget):
    """交互式绘图视图
    
    集成了：
    1. 顶部配置面板 (ConfigPanel)
    2. 左侧工具栏 (VerticalToolPanel)
    3. 中央绘图画布 (InteractiveDrawingWidget)
    """
    
    def __init__(self, parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0,
                 legacy_defaults: bool = False):
        """
        Args:
            parent: 父组件
            scale_factor: 缩放比例
            grid_size: 网格大小
            grid_spacing: 网格间距
            legacy_defaults: 为 True 时默认激活旧版光标(平移)工具；默认 False 激活「选择」工具 (D01)
        """
        super().__init__(parent)
        self.setObjectName('drawingView')
        self._legacy_defaults = bool(legacy_defaults)
        self._customCanvasBg: Optional[str] = None
        self._currentCanvasBg: str = "#F5F5F5"
        
        # 主布局
        vlayout = QVBoxLayout(self)
        vlayout.setContentsMargins(0, 0, 0, 0)
        vlayout.setSpacing(0)
        
        # 1. 顶部配置面板
        self.configPanel = ConfigPanel(self)
        vlayout.addWidget(self.configPanel)
        
        # 2. 下部区域 (工具栏 + 画布)
        hlayout = QHBoxLayout()
        hlayout.setSpacing(0)
        vlayout.addLayout(hlayout)
        
        # 工具栏
        self.toolPanel = VerticalToolPanel()
        self.toolPanel.setFixedWidth(60)
        hlayout.addWidget(self.toolPanel)
        
        # 创建绘图控件
        self.drawingWidget = InteractiveDrawingWidget(
            scale_factor=scale_factor,
            grid_size=grid_size,
            grid_spacing=grid_spacing
        )
        hlayout.addWidget(self.drawingWidget)
        
        # 捕获ESC键
        self.drawingWidget.installEventFilter(self)
        if self.drawingWidget.canvas and self.drawingWidget.canvas.native_widget:
            self.drawingWidget.canvas.native_widget.installEventFilter(self)
        
        # 初始化
        self._initTools()
        self._connectSignals()
        self._initStyle()
        _subscribe_surface(self, self._onThemeChanged)
        self._applyTheme()
        qconfig.themeChangedFinished.connect(self._onThemeChanged)
        
        # D01: 新版默认激活「选择」工具；显式 legacy_defaults=True 时保留旧版平移启动行为
        if self.toolPanel.toolButtons:
            if not self._legacy_defaults and len(self.toolPanel.toolButtons) > 1:
                self.toolPanel.toolButtons[1].click()
            else:
                self.toolPanel.toolButtons[0].click()

    def setCanvasBackgroundColor(self, color: Optional[Union[str, QColor, tuple, list]]) -> None:
        """显式设置不透明绘图画布底色；传 None 恢复跟随主题。"""
        self._customCanvasBg = None if color is None else _normalize_opaque_hex(color)
        canvas = getattr(self.drawingWidget, "canvas", None)
        if canvas is not None and hasattr(canvas, "set_background_color"):
            canvas.set_background_color(self._customCanvasBg)
        self._applyTheme()

    def canvasBackgroundColor(self) -> str:
        """返回当前实际生效的不透明 #RRGGBB 画布底色。"""
        canvas = getattr(self.drawingWidget, "canvas", None)
        if canvas is not None and hasattr(canvas, "background_color"):
            return canvas.background_color()
        return self._currentCanvasBg

    def hasCustomCanvasBackgroundColor(self) -> bool:
        return self._customCanvasBg is not None

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._onThemeChanged)
        self._applyTheme()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is not None and event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._onThemeChanged)
            self._applyTheme()

    def _onThemeChanged(self):
        self._applyTheme()

    def _applyTheme(self):
        is_dark = isDarkTheme()
        if hasattr(self.configPanel, "_applySurfaceTokens"):
            self.configPanel._applySurfaceTokens()
        target = _resolve_opaque_canvas_hex(self, is_dark, self._customCanvasBg)
        self._currentCanvasBg = target
        canvas = getattr(self.drawingWidget, "canvas", None)
        if canvas is not None and hasattr(canvas, "set_theme"):
            # Keep drawing engine untouched while honoring explicit opaque canvas & custom color
            if self._customCanvasBg is not None and hasattr(canvas, "set_background_color"):
                canvas.set_background_color(self._customCanvasBg)
            else:
                canvas.set_theme(is_dark, surface_color=target)
        elif hasattr(self.drawingWidget, 'set_theme'):
            self.drawingWidget.set_theme(is_dark)

    def shutdown(self):
        """幂等释放主题订阅与画布资源。"""
        try:
            qconfig.themeChangedFinished.disconnect(self._onThemeChanged)
        except Exception:
            pass
        try:
            from ...common import material_surface
            if hasattr(material_surface, "unsubscribe_material_surface"):
                material_surface.unsubscribe_material_surface(self, self._onThemeChanged)
                material_surface.unsubscribe_material_surface(self.configPanel)
        except Exception:
            pass
        try:
            designTokens.unsubscribe(self, self._onThemeChanged)
            designTokens.unsubscribe(self.configPanel)
        except Exception:
            pass
        if hasattr(self.drawingWidget, 'shutdown'):
            self.drawingWidget.shutdown()
            
    def eventFilter(self, obj, e):
        is_target = (obj is self.drawingWidget)
        if not is_target and self.drawingWidget.canvas and self.drawingWidget.canvas.native_widget:
            if obj is self.drawingWidget.canvas.native_widget:
                is_target = True

        if is_target and e.type() == QEvent.KeyPress:
            if e.key() == Qt.Key_Escape:
                im = getattr(self.drawingWidget.canvas, 'interaction_manager', None)
                if im is not None and im.handleEscape():
                    if im.getMode() == InteractionMode.MOVE and len(self.toolPanel.toolButtons) > 1:
                        self.toolPanel.toolButtons[1].setChecked(True)
                        self.configPanel.stack.setCurrentIndex(1)
                    if hasattr(self.drawingWidget.canvas, '_clearPreview'):
                        self.drawingWidget.canvas._clearPreview()
                    if self.drawingWidget.canvas and self.drawingWidget.canvas.canvas:
                        self.drawingWidget.canvas.canvas.update()
                    return True
        return super().eventFilter(obj, e)

    def _initTools(self):
        # 清空现有工具
        self.toolPanel.clearTools()
        
        # 1. 光标 (View)
        self.toolPanel.addTool({
            'name': 'cursor',
            'icon': DrawIcon.CURSOR,
            'tooltip': '光标模式',
            'mode': InteractionMode.DEFAULT
        })
        
        # 2. 移动 (Move)
        self.toolPanel.addTool({
            'name': 'move',
            'icon': DrawIcon.MOVE,
            'tooltip': '移动模式',
            'mode': InteractionMode.MOVE
        })
        
        # 3. 点 (Point)
        self.toolPanel.addTool({
            'name': 'point',
            'icon': DrawIcon.POINT,
            'tooltip': '点',
            'mode': InteractionMode.DRAW_POINT
        })
        
        # 4. 线条 (Line/Bezier)
        lineBtn = self.toolPanel.addTool({
            'name': 'line_group',
            'icon': DrawIcon.LINE,
            'tooltip': '线条工具',
            'subOptions': [
                {'name': '多段线', 'icon': DrawIcon.LINE, 'mode': InteractionMode.DRAW_LINE, 'checked': True},
                {'name': '贝塞尔曲线', 'icon': DrawIcon.CURVE, 'mode': InteractionMode.DRAW_BEZIER}
            ]
        })
        lineBtn.subOptionChanged.connect(self._onSubOptionChanged)
        
        # 5. 形状 (Rect/Circle/Polygon)
        shapeBtn = self.toolPanel.addTool({
            'name': 'shape_group',
            'icon': DrawIcon.RECTANGLE,
            'tooltip': '形状工具',
            'subOptions': [
                {'name': '矩形', 'icon': DrawIcon.RECTANGLE, 'mode': InteractionMode.DRAW_RECTANGLE, 'checked': True},
                {'name': '椭圆', 'icon': DrawIcon.ELLIPSE, 'mode': InteractionMode.DRAW_ELLIPSE},
                {'name': '圆形', 'icon': DrawIcon.CIRCLE, 'mode': InteractionMode.DRAW_CIRCLE},
                {'name': '多边形', 'icon': DrawIcon.POLYGON, 'mode': InteractionMode.DRAW_POLYGON}
            ]
        })
        shapeBtn.subOptionChanged.connect(self._onSubOptionChanged)
        
    def _onSubOptionChanged(self, index, option):
        sender = self.sender()
        if sender.isChecked():
            mode = option.get('mode')
            if mode:
                self.drawingWidget.setInteractionMode(mode)
                
            # 更新配置面板图标
            icon = option.get('icon')
            name = sender.toolData().get('name')
            if name == 'line_group':
                self.configPanel.updatePageIcon(3, icon)
            elif name == 'shape_group':
                self.configPanel.updatePageIcon(4, icon)
                
            # 强制更新样式以确保切换工具时应用正确的样式
            # 找到对应的 ConfigPanel 索引
            panel_idx = 0
            if name == 'line_group':
                panel_idx = 3
            elif name == 'shape_group':
                panel_idx = 4
            self.configPanel.forceUpdateStyle(panel_idx)

    def _connectSignals(self):
        self.toolPanel.toolChanged.connect(self._onToolChanged)
        self.drawingWidget.interactionModeChanged.connect(self._onModeChanged)
        self.configPanel.styleChanged.connect(self._onStyleChanged)
        self.configPanel.handlesChanged.connect(self.drawingWidget.setCreateHandles)
        
    def _initStyle(self):
        style = StyleData(
            lineWidth=2.0,
            lineColor=(0, 0.6, 1.0, 1.0),
            fillColor=(0, 0.6, 1.0, 0.3),
            borderColor=(0, 0.6, 1.0, 1.0),
            borderWidth=2.0
        )
        self.drawingWidget.setDefaultStyle(style)
        self.configPanel.setStyleData(style)
        
    def _onToolChanged(self, button):
        # 工具栏点击 -> 设置画布模式
        data = button.toolData()
        name = data.get('name')
        
        mode = InteractionMode.DEFAULT
        icon = data.get('icon') # Default icon
        
        if name == 'line_group' or name == 'shape_group':
            sub = button.currentSubOption()
            if sub:
                mode = sub.get('mode', InteractionMode.DEFAULT)
                icon = sub.get('icon')
        else:
            mode = data.get('mode', InteractionMode.DEFAULT)
            
        self.drawingWidget.setInteractionMode(mode)
        
        # 切换配置面板页面
        if name == 'cursor':
            self.configPanel.stack.setCurrentIndex(0)
            self.configPanel.updatePageIcon(0, icon)
        elif name == 'move':
            self.configPanel.stack.setCurrentIndex(1)
            self.configPanel.updatePageIcon(1, icon)
        elif name == 'point':
            self.configPanel.stack.setCurrentIndex(2)
            self.configPanel.updatePageIcon(2, icon)
        elif name == 'line_group':
            self.configPanel.stack.setCurrentIndex(3)
            self.configPanel.updatePageIcon(3, icon)
        elif name == 'shape_group':
            self.configPanel.stack.setCurrentIndex(4)
            self.configPanel.updatePageIcon(4, icon)
            
        # 强制更新样式
        self.configPanel.forceUpdateStyle(self.configPanel.stack.currentIndex())

    def _onModeChanged(self, mode):
        # 模式改变 -> 更新配置面板
        index = 0
        if mode == InteractionMode.DEFAULT:
            index = 0
        elif mode == InteractionMode.MOVE:
            index = 1
        elif mode in [InteractionMode.DRAW_POINT]:
            index = 2
        elif mode in [InteractionMode.DRAW_LINE, InteractionMode.DRAW_BEZIER]:
            index = 3
        elif mode in [InteractionMode.DRAW_RECTANGLE, InteractionMode.DRAW_CIRCLE, 
                     InteractionMode.DRAW_ELLIPSE, InteractionMode.DRAW_POLYGON]:
            index = 4
            
        if self.configPanel.stack.currentIndex() != index:
            self.configPanel.stack.setCurrentIndex(index)
            
        # 强制更新样式
        self.configPanel.forceUpdateStyle(index)

    def _onStyleChanged(self, style):
        self.drawingWidget.setDefaultStyle(style)

    def setCreateHandles(self, enabled: bool):
        self.configPanel.setHandlesState(enabled)
        self.drawingWidget.setCreateHandles(enabled)
