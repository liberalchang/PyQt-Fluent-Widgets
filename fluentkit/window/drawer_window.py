# coding:utf-8
import weakref

from PySide6.QtCore import Qt, QRect, QPropertyAnimation, QEasingCurve, QEvent, QAbstractAnimation
from typing import Optional
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QApplication

from ..common.config import Theme, qconfig
from ..common.design_tokens import (
    MaterialMode,
    MotionToken,
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
)
from ..common.style_sheet import StyleSheetBase, getStyleSheet, setStyleSheet
from .material_controller import controller_for


class _DrawerStyleSheet(StyleSheetBase):
    """抽屉公共样式表，自动响应浅深主题、语义色、密度、局部覆盖与禁用态"""

    def __init__(self, widget=None):
        super().__init__()
        self._widget_ref = weakref.ref(widget) if widget is not None else None

    def path(self, theme=Theme.AUTO):
        return ""

    def content(self, theme=Theme.AUTO):
        theme = qconfig.theme if theme == Theme.AUTO else theme
        w = self._widget_ref() if self._widget_ref is not None else None

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, theme=theme, widget=w))
        bg_disabled = colorToQss(semanticColor(SemanticColor.BG_DISABLED, theme=theme, widget=w))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=w))
        border_disabled = colorToQss(semanticColor(SemanticColor.BORDER_DISABLED, theme=theme, widget=w))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=w))
        text_disabled = colorToQss(semanticColor(SemanticColor.TEXT_DISABLED, theme=theme, widget=w))
        hover_bg = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=w))
        pressed_bg = colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=w))
        focus_ring = colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=w))

        radius = designMetric("drawerBorderRadius", widget=w, default=0)
        btn_radius = designMetric("controlRadius", widget=w, default=4)
        title_font_size = designMetric("drawerTitleFontSize", widget=w, default=16)
        focus_width = designMetric("focusRingWidth", widget=w, default=2)

        return f"""
            Drawer {{
                background: {bg};
                border: 1px solid {border};
                border-radius: {radius}px;
            }}
            Drawer:disabled {{
                background: {bg_disabled};
                border: 1px solid {border_disabled};
            }}
            Drawer QLabel#drawerTitleLabel {{
                font-weight: bold;
                font-size: {title_font_size}px;
                color: {text};
            }}
            Drawer QLabel#drawerTitleLabel:disabled {{
                color: {text_disabled};
            }}
            Drawer QPushButton#drawerCloseButton {{
                border: none;
                font-size: 20px;
                border-radius: {btn_radius}px;
                color: {text};
                background: transparent;
            }}
            Drawer QPushButton#drawerCloseButton:hover {{
                background: {hover_bg};
            }}
            Drawer QPushButton#drawerCloseButton:pressed {{
                background: {pressed_bg};
            }}
            Drawer QPushButton#drawerCloseButton:focus {{
                border: {focus_width}px solid {focus_ring};
            }}
            Drawer QPushButton#drawerCloseButton:disabled {{
                color: {text_disabled};
                background: transparent;
            }}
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
        self._previous_focus_ref = None
        self._drawer_style_sheet = _DrawerStyleSheet(self)
        
        # 公共内容布局
        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        
        # 初始化 UI
        self._init_ui()
        if self.parent_container is not None:
            self.parent_container.installEventFilter(self)
        designTokens.subscribe(self, self._on_design_tokens_changed)
        
    def _init_ui(self):
        # 接入公共样式管理器，主题/强调色/语义色/密度/局部覆盖变化时自动更新现有实例
        setStyleSheet(self, self._drawer_style_sheet)
            
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        # 标题栏（可选，可隐藏或自定义）
        self.title_bar = QFrame(self)
        self.title_bar_layout = QHBoxLayout(self.title_bar)
        
        self.title_label = QLabel(self.title_bar)
        self.title_label.setObjectName("drawerTitleLabel")
        
        self.close_btn = QPushButton("×", self.title_bar)
        self.close_btn.setObjectName("drawerCloseButton")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.StrongFocus)
        self.close_btn.setAccessibleName(self.tr("Close"))
        self.close_btn.setToolTip(self.tr("Close"))
            
        self.close_btn.clicked.connect(lambda _checked=False: self.hide_drawer())
        
        self.title_bar_layout.addWidget(self.title_label)
        self.title_bar_layout.addStretch(1)
        self.title_bar_layout.addWidget(self.close_btn)
        
        # 添加到主布局
        self.main_layout.addWidget(self.title_bar)
        
        # 内容容器
        self.content_widget = QWidget(self)
        self.content_widget.setLayout(self.content_layout)
        self.main_layout.addWidget(self.content_widget)

        self._apply_design_tokens()
        
        # 初始隐藏状态
        self.hide()

    def _on_design_tokens_changed(self):
        self._apply_design_tokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, 'title_bar_layout'):
            self._apply_design_tokens()

    def _apply_design_tokens(self):
        mx = designMetric("drawerTitleMarginX", widget=self, default=16)
        my = designMetric("drawerTitleMarginY", widget=self, default=8)
        btn_size = designMetric("drawerCloseButtonSize", widget=self, default=32)

        self.title_bar_layout.setContentsMargins(mx, my, mx, my)
        self.close_btn.setFixedSize(btn_size, btn_size)
        self.setStyleSheet(getStyleSheet(self._drawer_style_sheet))

        # 若切换为减少动效时仍在动画中，立即进入正确终态
        if self.anim is not None and self.anim.state() == QAbstractAnimation.Running:
            if motionDuration(MotionToken.DRAWER, widget=self) <= 0:
                mode = self._anim_mode
                self._stop_animation()
                if mode == "show" and self.is_visible:
                    self.setGeometry(self._get_target_rect())
                    self.show()
                elif mode == "hide" and not self.is_visible:
                    self.setGeometry(self._get_initial_rect())
                    self.hide()

    def eventFilter(self, obj, event):
        if obj is self.parent_container and event.type() == QEvent.Resize:
            self.update_geometry()
        return super().eventFilter(obj, event)

    def _focusable_descendants(self):
        """Return enabled, visible, tab-focusable widgets inside this drawer."""
        result = []
        for child in self.findChildren(QWidget):
            if not child.isEnabled() or not child.isVisibleTo(self):
                continue
            if int(child.focusPolicy()) & int(Qt.TabFocus):
                result.append(child)
        # Prefer content widgets before close button? Keep close button reachable
        content_widgets = [w for w in result if self.content_widget.isAncestorOf(w)]
        other_widgets = [w for w in result if not self.content_widget.isAncestorOf(w)]
        return content_widgets + other_widgets

    def _capture_previous_focus(self, override_ref=None):
        if override_ref is not None:
            self._previous_focus_ref = override_ref
            return
        focus_widget = QApplication.focusWidget()
        if focus_widget is None or focus_widget is self or self.isAncestorOf(focus_widget):
            return
        self._previous_focus_ref = weakref.ref(focus_widget)

    def _focus_initial_widget(self):
        candidates = self._focusable_descendants()
        if candidates:
            candidates[0].setFocus(Qt.OtherFocusReason)
        elif self.isEnabled() and self.close_btn.isEnabled() and not self.close_btn.isHidden():
            self.close_btn.setFocus(Qt.OtherFocusReason)

    def _restore_previous_focus(self):
        ref = self._previous_focus_ref
        self._previous_focus_ref = None
        if ref is None:
            return
        prev = ref()
        if prev is None:
            return
        try:
            if (
                prev is not self
                and not self.isAncestorOf(prev)
                and prev.isEnabled()
                and prev.isVisible()
                and prev.window() is self.window()
            ):
                prev.setFocus(Qt.OtherFocusReason)
        except RuntimeError:
            pass

    def focusNextPrevChild(self, next: bool) -> bool:
        if self.is_visible:
            candidates = self._focusable_descendants()
            if candidates:
                cur = QApplication.focusWidget()
                if cur in candidates:
                    idx = candidates.index(cur)
                    target = candidates[(idx + (1 if next else -1)) % len(candidates)]
                else:
                    target = candidates[0] if next else candidates[-1]
                target.setFocus(Qt.TabFocusReason if next else Qt.BacktabFocusReason)
                return True
        return super().focusNextPrevChild(next)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.is_visible and self.isEnabled():
            self.hide_drawer()
            event.accept()
            return
        super().keyPressEvent(event)

    def set_title(self, title: str):
        self.title_label.setText(title)
        self.setAccessibleName(title)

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

    def show_drawer(self, size: int = 300, _previous_focus_ref=None):
        """ 显示抽屉
        
        :param size: 宽度（左右抽屉）或高度（顶底抽屉）
        """
        if self.is_visible:
            return
            
        self._capture_previous_focus(_previous_focus_ref)
        self._stop_animation()
        self.is_visible = True
        self.raise_()
        
        # 只固定滑动方向尺寸，另一方向跟随容器
        self._apply_size_constraints(size)

        duration = motionDuration(MotionToken.DRAWER, widget=self)
        if duration <= 0:
            self.setGeometry(self._get_target_rect())
            self.show()
            self._focus_initial_widget()
            return
            
        # 设置初始位置并显示
        self.setGeometry(self._get_initial_rect())
        self.show()
        self._focus_initial_widget()
        
        # 动画
        self._anim_mode = "show"
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(duration)
        self.anim.setEasingCurve(QEasingCurve.OutQuart)
        self.anim.setStartValue(self._get_initial_rect())
        self.anim.setEndValue(self._get_target_rect())
        self.anim.finished.connect(self._on_show_finished)
        self.anim.start()

    def hide_drawer(self, _restore_focus: bool = True):
        """ 隐藏抽屉 """
        if not self.is_visible:
            return
            
        self._stop_animation()
        self.is_visible = False

        duration = motionDuration(MotionToken.DRAWER, widget=self)
        if duration <= 0:
            self.setGeometry(self._get_initial_rect())
            self.hide()
            if isinstance(self.parent_container, DrawerWindow):
                self.parent_container._on_drawer_closed(self)
            if _restore_focus:
                self._restore_previous_focus()
            else:
                self._previous_focus_ref = None
            return
        
        self._anim_mode = "hide"
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(duration)
        self.anim.setEasingCurve(QEasingCurve.InQuart)
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(self._get_initial_rect())
        self.anim.finished.connect(self._on_hide_finished)
        self.anim.start()
        
        # 通知父容器隐藏遮罩
        if isinstance(self.parent_container, DrawerWindow):
            self.parent_container._on_drawer_closed(self)

        if _restore_focus:
            self._restore_previous_focus()
        else:
            self._previous_focus_ref = None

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
    
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._generated_mask_style = ""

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
        self.mask.hide()
        self.mask.installEventFilter(self)

        # 记录当前激活的抽屉
        self.active_drawer = None
        self._materialController = None
        if self.isWindow():
            self._materialController = controller_for(self)
            if self._materialController is not None:
                self._materialController.resultChanged.connect(self._onMaterialResultChanged)
        designTokens.subscribe(self, self._apply_mask_style)
        self._apply_mask_style()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.StyleChange and hasattr(self, "_generated_mask_style"):
            self._syncCustomStyleBackground()

    def showEvent(self, event):
        super().showEvent(event)
        if self._hasCustomStyleSheet():
            self.style().unpolish(self)
            self.style().polish(self)
            self._syncCustomStyleBackground()

    def _isTranslucentBackdropActive(self) -> bool:
        ctrl = self._materialController
        if ctrl is None:
            return False
        res = ctrl.result
        return bool(
            res.appliedToWindow
            and res.apiAccepted
            and res.effective in (MaterialMode.MICA, MaterialMode.MICA_ALT, MaterialMode.ACRYLIC)
        )

    def _hasCustomStyleSheet(self) -> bool:
        current = self.styleSheet()
        return bool(current) and current != self._generated_mask_style

    def _syncCustomStyleBackground(self):
        # Qt sets WA_NoSystemBackground with WA_TranslucentBackground, which makes it
        # skip QSS background painting. A caller-supplied QSS must keep painting.
        if (
            self._hasCustomStyleSheet()
            and self.testAttribute(Qt.WA_TranslucentBackground)
            and self.testAttribute(Qt.WA_NoSystemBackground)
        ):
            self.setAttribute(Qt.WA_NoSystemBackground, False)

    def _onMaterialResultChanged(self, _result=None):
        self._apply_mask_style()
        self._syncCustomStyleBackground()
        self.update()

    def paintEvent(self, event):
        if self._isTranslucentBackdropActive() and not self._hasCustomStyleSheet():
            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def _apply_mask_style(self):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        win_bg = "transparent" if self._isTranslucentBackdropActive() else bg
        generated = f"DrawerWindow {{ background-color: {win_bg}; color: {fg}; }}"
        current = self.styleSheet()
        if not current or current == self._generated_mask_style:
            self._generated_mask_style = generated
            self.setStyleSheet(generated)
        mask_bg = colorToQss(semanticColor(SemanticColor.BG_MASK, widget=self.mask))
        self.mask.setStyleSheet(f"background: {mask_bg};")

    def eventFilter(self, obj, event):
        if obj == self.mask and event.type() == QEvent.MouseButtonPress:
            self.hide_all_drawers()
            return True
        if obj == self.mask and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.hide_all_drawers()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if (
            event.key() == Qt.Key_Escape
            and self.active_drawer is not None
            and self.active_drawer.is_visible
            and self.active_drawer.isEnabled()
        ):
            self.active_drawer.hide_drawer()
            event.accept()
            return
        super().keyPressEvent(event)
        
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
        inherited_focus_ref = None
        # 如果方向不同，关闭当前激活的抽屉并保留最初的触发焦点
        if self.active_drawer and self.active_drawer.direction != direction:
            inherited_focus_ref = self.active_drawer._previous_focus_ref
            self.active_drawer.hide_drawer(_restore_focus=False)
            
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
            drawer.show_drawer(size, _previous_focus_ref=inherited_focus_ref)

    def hide_all_drawers(self):
        if self.active_drawer:
            self.active_drawer.hide_drawer()

    def _on_drawer_closed(self, drawer):
        # 仅在当前激活抽屉关闭时隐藏遮罩，避免切换抽屉时跨实例干扰
        if self.active_drawer is drawer:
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
