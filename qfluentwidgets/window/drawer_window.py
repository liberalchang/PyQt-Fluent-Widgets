# coding:utf-8
from PySide6.QtCore import Qt, QRect, QPropertyAnimation, QEasingCurve, QEvent, QAbstractAnimation
from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel, QPushButton, QHBoxLayout

from ..common.config import Theme, qconfig
from ..common.style_sheet import StyleSheetBase, setStyleSheet


class _DrawerStyleSheet(StyleSheetBase):
    """抽屉公共样式表，自动响应浅深主题、强调色与禁用态"""

    def path(self, theme=Theme.AUTO):
        return ""

    def content(self, theme=Theme.AUTO):
        theme = qconfig.theme if theme == Theme.AUTO else theme
        if theme == Theme.DARK:
            return """
                Drawer {
                    background: #2c2c2c;
                    border: 1px solid #3d3d3d;
                    border-radius: 0px;
                }
                Drawer:disabled {
                    background: #232323;
                    border: 1px solid #333333;
                }
                Drawer QLabel#drawerTitleLabel {
                    font-weight: bold;
                    font-size: 16px;
                    color: #ffffff;
                }
                Drawer QLabel#drawerTitleLabel:disabled {
                    color: rgba(255, 255, 255, 0.36);
                }
                Drawer QPushButton#drawerCloseButton {
                    border: none;
                    font-size: 20px;
                    border-radius: 4px;
                    color: #ffffff;
                    background: transparent;
                }
                Drawer QPushButton#drawerCloseButton:hover {
                    background: #3e3e3e;
                }
                Drawer QPushButton#drawerCloseButton:pressed {
                    background: #4e4e4e;
                }
                Drawer QPushButton#drawerCloseButton:focus {
                    border: 1px solid --ThemeColorPrimary;
                }
                Drawer QPushButton#drawerCloseButton:disabled {
                    color: rgba(255, 255, 255, 0.36);
                    background: transparent;
                }
            """
        return """
            Drawer {
                background: #ffffff;
                border: 1px solid #e5e5e5;
                border-radius: 0px;
            }
            Drawer:disabled {
                background: #f5f5f5;
                border: 1px solid #e0e0e0;
            }
            Drawer QLabel#drawerTitleLabel {
                font-weight: bold;
                font-size: 16px;
                color: #000000;
            }
            Drawer QLabel#drawerTitleLabel:disabled {
                color: rgba(0, 0, 0, 0.36);
            }
            Drawer QPushButton#drawerCloseButton {
                border: none;
                font-size: 20px;
                border-radius: 4px;
                color: #000000;
                background: transparent;
            }
            Drawer QPushButton#drawerCloseButton:hover {
                background: #e5e5e5;
            }
            Drawer QPushButton#drawerCloseButton:pressed {
                background: #cccccc;
            }
            Drawer QPushButton#drawerCloseButton:focus {
                border: 1px solid --ThemeColorPrimary;
            }
            Drawer QPushButton#drawerCloseButton:disabled {
                color: rgba(0, 0, 0, 0.36);
                background: transparent;
            }
        """


_drawer_style_sheet = _DrawerStyleSheet()


class Drawer(QFrame):
    """ 抽屉组件
    
    支持从四个方向（左、右、顶、底）滑出的抽屉
    """
    
    def __init__(self, parent_container: QWidget, direction: str):
        super().__init__(parent_container)
        self.parent_container = parent_container
        self.direction = direction  # left, right, top, bottom
        self.is_visible = False
        self._drawer_size = 300
        self.anim = None
        self._anim_mode = None  # "show" | "hide" | None
        
        # 公共内容布局
        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        
        # 初始化 UI
        self._init_ui()
        if self.parent_container is not None:
            self.parent_container.installEventFilter(self)
        
    def _init_ui(self):
        # 接入公共样式管理器，主题/强调色变化时自动更新现有实例
        setStyleSheet(self, _drawer_style_sheet)
            
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        # 标题栏（可选，可隐藏或自定义）
        self.title_bar = QFrame(self)
        self.title_bar_layout = QHBoxLayout(self.title_bar)
        self.title_bar_layout.setContentsMargins(16, 8, 16, 8)
        
        self.title_label = QLabel(self.title_bar)
        self.title_label.setObjectName("drawerTitleLabel")
        
        self.close_btn = QPushButton("×", self.title_bar)
        self.close_btn.setObjectName("drawerCloseButton")
        self.close_btn.setFixedSize(32, 32)
        self.close_btn.setCursor(Qt.PointingHandCursor)
            
        self.close_btn.clicked.connect(self.hide_drawer)
        
        self.title_bar_layout.addWidget(self.title_label)
        self.title_bar_layout.addStretch(1)
        self.title_bar_layout.addWidget(self.close_btn)
        
        # 添加到主布局
        self.main_layout.addWidget(self.title_bar)
        
        # 内容容器
        self.content_widget = QWidget(self)
        self.content_widget.setLayout(self.content_layout)
        self.main_layout.addWidget(self.content_widget)
        
        # 初始隐藏状态
        self.hide()

    def eventFilter(self, obj, event):
        if obj is self.parent_container and event.type() == QEvent.Resize:
            self.update_geometry()
        return super().eventFilter(obj, event)

    def set_title(self, title: str):
        self.title_label.setText(title)

    def _apply_size_constraints(self, size: int):
        """只固定滑动方向尺寸，另一方向跟随父容器"""
        self._drawer_size = size
        if self.direction in ("left", "right"):
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.setFixedWidth(size)
        else:
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
            self.setFixedHeight(size)

    def _stop_animation(self):
        if self.anim is not None:
            try:
                self.anim.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.anim.stop()
            self.anim = None
        self._anim_mode = None

    def _get_initial_rect(self):
        """ 根据方向获取初始隐藏位置 """
        container_rect = self.parent_container.rect()
        if self.direction == "left":
            w = self._drawer_size
            return QRect(-w, 0, w, container_rect.height())
        elif self.direction == "right":
            w = self._drawer_size
            return QRect(container_rect.width(), 0, w, container_rect.height())
        elif self.direction == "top":
            h = self._drawer_size
            return QRect(0, -h, container_rect.width(), h)
        elif self.direction == "bottom":
            h = self._drawer_size
            return QRect(0, container_rect.height(), container_rect.width(), h)
        return QRect()

    def _get_target_rect(self):
        """ 根据方向获取显示位置 """
        container_rect = self.parent_container.rect()
        if self.direction == "left":
            w = self._drawer_size
            return QRect(0, 0, w, container_rect.height())
        elif self.direction == "right":
            w = self._drawer_size
            return QRect(container_rect.width() - w, 0, w, container_rect.height())
        elif self.direction == "top":
            h = self._drawer_size
            return QRect(0, 0, container_rect.width(), h)
        elif self.direction == "bottom":
            h = self._drawer_size
            return QRect(0, container_rect.height() - h, container_rect.width(), h)
        return QRect()

    def show_drawer(self, size: int = 300):
        """ 显示抽屉
        
        :param size: 宽度（左右抽屉）或高度（顶底抽屉）
        """
        if self.is_visible:
            return
            
        self._stop_animation()
        self.is_visible = True
        self.raise_()
        
        # 只固定滑动方向尺寸，另一方向跟随容器
        self._apply_size_constraints(size)
            
        # 设置初始位置并显示
        self.setGeometry(self._get_initial_rect())
        self.show()
        
        # 动画
        self._anim_mode = "show"
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(250)
        self.anim.setEasingCurve(QEasingCurve.OutQuart)
        self.anim.setStartValue(self._get_initial_rect())
        self.anim.setEndValue(self._get_target_rect())
        self.anim.finished.connect(self._on_show_finished)
        self.anim.start()

    def hide_drawer(self):
        """ 隐藏抽屉 """
        if not self.is_visible:
            return
            
        self._stop_animation()
        self.is_visible = False
        
        self._anim_mode = "hide"
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(250)
        self.anim.setEasingCurve(QEasingCurve.InQuart)
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(self._get_initial_rect())
        self.anim.finished.connect(self._on_hide_finished)
        self.anim.start()
        
        # 通知父容器隐藏遮罩
        if isinstance(self.parent_container, DrawerWindow):
            self.parent_container._on_drawer_closed(self)

    def _on_show_finished(self):
        self._anim_mode = None
        if self.is_visible:
            self.setGeometry(self._get_target_rect())

    def _on_hide_finished(self):
        self._anim_mode = None
        if not self.is_visible:
            self.hide()
        
    def update_geometry(self):
        """ 父容器调整大小时更新几何形状（支持动画中缩放） """
        container_rect = self.parent_container.rect()
        anim_running = (
            self.anim is not None
            and self.anim.state() == QAbstractAnimation.Running
        )
        if anim_running and self._anim_mode == "show" and self.is_visible:
            target = self._get_target_rect()
            initial = self._get_initial_rect()
            self.anim.setStartValue(initial)
            self.anim.setEndValue(target)
            cur = self.geometry()
            if self.direction in ("left", "right"):
                cur.setY(0)
                cur.setHeight(container_rect.height())
                if self.direction == "right":
                    # 保持动画相对进度的同时跟随容器右边缘
                    progress = self._drawer_size - (container_rect.width() - cur.x())
                    cur.moveLeft(min(container_rect.width(), max(target.x(), container_rect.width() - max(0, progress))))
            else:
                cur.setX(0)
                cur.setWidth(container_rect.width())
                if self.direction == "bottom":
                    progress = self._drawer_size - (container_rect.height() - cur.y())
                    cur.moveTop(min(container_rect.height(), max(target.y(), container_rect.height() - max(0, progress))))
            self.setGeometry(cur)
        elif anim_running and self._anim_mode == "hide" and not self.is_visible:
            initial = self._get_initial_rect()
            target = self._get_target_rect()
            self.anim.setStartValue(target)
            self.anim.setEndValue(initial)
            cur = self.geometry()
            if self.direction in ("left", "right"):
                cur.setY(0)
                cur.setHeight(container_rect.height())
            else:
                cur.setX(0)
                cur.setWidth(container_rect.width())
            self.setGeometry(cur)
        elif self.is_visible:
            self.setGeometry(self._get_target_rect())


class DrawerWindow(QWidget):
    """ 带抽屉的窗口组件
    
    包含左、右、顶、底四个方向的抽屉容器
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 中心内容布局
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        # 初始化抽屉
        self.left_drawer = Drawer(self, "left")
        self.right_drawer = Drawer(self, "right")
        self.top_drawer = Drawer(self, "top")
        self.bottom_drawer = Drawer(self, "bottom")
        
        # 遮罩层
        self.mask = QFrame(self)
        self.mask.setStyleSheet("background: rgba(0, 0, 0, 0.3);")
        self.mask.hide()
        self.mask.installEventFilter(self)
        
        # 记录当前激活的抽屉
        self.active_drawer = None

    def eventFilter(self, obj, event):
        if obj == self.mask and event.type() == QEvent.MouseButtonPress:
            self.hide_all_drawers()
            return True
        return super().eventFilter(obj, event)
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.mask.setGeometry(self.rect())
        
        # 更新激活抽屉的几何形状
        if self.active_drawer and self.active_drawer.is_visible:
            self.active_drawer.update_geometry()

    def show_drawer(self, direction: str, size: int = 300, title: str = None):
        """ 显示指定方向的抽屉
        
        :param direction: 'left', 'right', 'top', 'bottom'
        :param size: 抽屉尺寸（宽或高）
        :param title: 抽屉标题
        """
        # 如果方向不同，关闭当前激活的抽屉
        if self.active_drawer and self.active_drawer.direction != direction:
            self.active_drawer.hide_drawer()
            
        drawer = None
        if direction == "left":
            drawer = self.left_drawer
        elif direction == "right":
            drawer = self.right_drawer
        elif direction == "top":
            drawer = self.top_drawer
        elif direction == "bottom":
            drawer = self.bottom_drawer
            
        if drawer:
            self.active_drawer = drawer
            if title:
                drawer.set_title(title)
                
            self.mask.raise_()
            self.mask.show()
            drawer.show_drawer(size)

    def hide_all_drawers(self):
        if self.active_drawer:
            self.active_drawer.hide_drawer()

    def _on_drawer_closed(self, drawer):
        # 抽屉关闭时隐藏遮罩
        self.mask.hide()
        self.active_drawer = None

    def set_central_widget(self, widget: QWidget):
        """ 设置中心内容组件 """
        # 清除现有布局项
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        self.layout.addWidget(widget)
        # 确保抽屉和遮罩在最上层
        self.mask.raise_()
        self.left_drawer.raise_()
        self.right_drawer.raise_()
        self.top_drawer.raise_()
        self.bottom_drawer.raise_()
