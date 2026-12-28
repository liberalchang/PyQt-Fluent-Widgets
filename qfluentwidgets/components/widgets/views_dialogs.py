# coding:utf-8
"""Fluent flyout-style dialog and top-navigation multi-page dialog."""
from typing import Dict, Optional, Union

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIcon, FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    subscribe_material_surface,
    surface_spec,
)
from ...common.screen import getCurrentScreenGeometry
from ..dialog_box.mask_dialog_base import MaskDialogBase
from ..navigation.navigation_panel import NavigationItemPosition
from ..navigation.top_navigation_bar import TopNavigationBar
from ._m3_utils import paintIcon
from .button import PrimaryPushButton, PushButton, TransparentToolButton
from .label import ImageLabel


class _DialogIconLabel(QWidget):
    """Crisp themed icon slot for FlyoutDialog."""

    def __init__(self, icon=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._icon = icon
        self.setFixedSize(28, 28)
        self.setVisible(icon is not None)

    def setIcon(self, icon):
        self._icon = icon
        self.setVisible(icon is not None)
        self.update()

    def paintEvent(self, e):
        if self._icon is None:
            return
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        fg = semanticColor(SemanticColor.ACCENT, widget=self)
        paintIcon(self._icon, painter, QRectF(2, 2, 24, 24), color=fg, enabled=self.isEnabled())


class FlyoutDialog(MaskDialogBase):
    """Flyout-style dialog with optional mask, title, content, image, icon, and action buttons.

    Can be used as a centered modal dialog (``exec()``) or anchored near a target
    widget via ``FlyoutDialog.create(..., target=widget)``.
    """

    closed = Signal()

    def __init__(
        self,
        title: str = "",
        content: str = "",
        icon: Optional[Union[FluentIconBase, QIcon, str]] = None,
        image=None,
        isClosable: bool = True,
        parent: Optional[QWidget] = None,
        *,
        yesText: str = "确定",
        cancelText: str = "取消",
        showButtons: bool = True,
        target: Optional[Union[QWidget, QPoint]] = None,
    ):
        """Initialize FlyoutDialog.

        Parameters
        ----------
        title: str
            Dialog header title text.
        content: str
            Body description text.
        icon: FluentIconBase | QIcon | str, optional
            Optional leading icon.
        image: str | QPixmap | QImage, optional
            Optional header image.
        isClosable: bool, default True
            Whether to show the top-right close button and allow Escape/mask dismissal.
        parent: QWidget, optional
            Parent widget.
        yesText: str, default "确定"
            Primary confirmation button label.
        cancelText: str, default "取消"
            Secondary cancel button label.
        showButtons: bool, default True
            Whether to display the bottom action button bar.
        target: QWidget | QPoint, optional
            Optional anchor widget or global point for flyout-style placement.
        """
        super().__init__(parent=parent)
        self._isClosable = bool(isClosable)
        self._target = target
        self._title = ""
        self._content = ""
        self._closedEmitted = False

        self.setClosableOnMaskClicked(self._isClosable)
        self.setAccessibleName(title or "弹出对话框")

        self.widget.setMinimumWidth(300)
        self.widget.setMaximumWidth(520)

        self.vBoxLayout = QVBoxLayout(self.widget)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(0)

        self.imageLabel = ImageLabel(self.widget)
        self.imageLabel.setBorderRadius(10, 10, 0, 0)
        self.vBoxLayout.addWidget(self.imageLabel)

        self.bodyFrame = QWidget(self.widget)
        self.bodyLayout = QVBoxLayout(self.bodyFrame)
        self.bodyLayout.setContentsMargins(20, 18, 20, 16)
        self.bodyLayout.setSpacing(10)

        self.headerLayout = QHBoxLayout()
        self.headerLayout.setContentsMargins(0, 0, 0, 0)
        self.headerLayout.setSpacing(10)

        self.iconWidget = _DialogIconLabel(icon, self.bodyFrame)
        self.titleLabel = QLabel(self.bodyFrame)
        self.titleLabel.setWordWrap(True)
        self.titleLabel.setFont(getFont(designMetric("dialogTitleFontSize", widget=self, default=16)))
        self.closeButton = TransparentToolButton(FluentIcon.CLOSE, self.bodyFrame)
        self.closeButton.setFixedSize(28, 28)
        self.closeButton.setIconSize(QSize(12, 12))
        self.closeButton.setVisible(self._isClosable)
        self.closeButton.setToolTip(self.tr("Close"))
        self.closeButton.setAccessibleName("关闭")
        self.closeButton.clicked.connect(self.reject)

        self.headerLayout.addWidget(self.iconWidget, 0, Qt.AlignTop)
        self.headerLayout.addWidget(self.titleLabel, 1, Qt.AlignVCenter)
        self.headerLayout.addWidget(self.closeButton, 0, Qt.AlignTop)
        self.bodyLayout.addLayout(self.headerLayout)

        self.contentLabel = QLabel(self.bodyFrame)
        self.contentLabel.setWordWrap(True)
        self.contentLabel.setFont(getFont(designMetric("dialogBodyFontSize", widget=self, default=13)))
        self.bodyLayout.addWidget(self.contentLabel)

        self.viewLayout = QVBoxLayout()
        self.viewLayout.setContentsMargins(0, 0, 0, 0)
        self.viewLayout.setSpacing(8)
        self.bodyLayout.addLayout(self.viewLayout)

        self.buttonGroup = QFrame(self.widget)
        self.buttonLayout = QHBoxLayout(self.buttonGroup)
        self.buttonLayout.setContentsMargins(20, 12, 20, 16)
        self.buttonLayout.setSpacing(10)
        self.buttonLayout.addStretch(1)

        self.cancelButton = PushButton(cancelText, self.buttonGroup)
        self.yesButton = PrimaryPushButton(yesText, self.buttonGroup)
        self.cancelButton.setMinimumWidth(84)
        self.yesButton.setMinimumWidth(84)
        self.yesButton.setDefault(True)
        self.cancelButton.clicked.connect(self.reject)
        self.yesButton.clicked.connect(self.accept)

        self.buttonLayout.addWidget(self.cancelButton)
        self.buttonLayout.addWidget(self.yesButton)
        self.buttonGroup.setVisible(bool(showButtons))

        self.vBoxLayout.addWidget(self.bodyFrame, 1)
        self.vBoxLayout.addWidget(self.buttonGroup, 0)

        self.setTitle(title)
        self.setContent(content)
        self.setImage(image)

        if target is not None:
            self.setMaskColor(QColor(0, 0, 0, 0))
            self._hBoxLayout.setContentsMargins(0, 0, 0, 0)
            self._hBoxLayout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            self.setFixedSize(self.widget.sizeHint())

        subscribe_material_surface(self, self._applyColors)
        self._applyColors()

    def _applyColors(self):
        self._syncPopupSurface()
        t_pal = self.titleLabel.palette()
        t_pal.setColor(self.titleLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.titleLabel.setPalette(t_pal)

        c_pal = self.contentLabel.palette()
        c_pal.setColor(self.contentLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.contentLabel.setPalette(c_pal)

        spec = surface_spec(self, SurfaceRole.POPUP, "normal")
        self.buttonGroup.setStyleSheet(
            f"QFrame {{ border-top: 1px solid rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()}); background: transparent; }}"
        )

    def title(self) -> str:
        """Return dialog title text."""
        return self._title

    def setTitle(self, title: str):
        """Set dialog title text."""
        self._title = "" if title is None else str(title)
        self.titleLabel.setText(self._title)
        self.titleLabel.setVisible(bool(self._title))

    def content(self) -> str:
        """Return dialog body text."""
        return self._content

    def setContent(self, content: str):
        """Set dialog body text."""
        self._content = "" if content is None else str(content)
        self.contentLabel.setText(self._content)
        self.contentLabel.setVisible(bool(self._content))

    def setIcon(self, icon: Optional[Union[FluentIconBase, QIcon, str]]):
        """Set optional leading header icon."""
        self.iconWidget.setIcon(icon)

    def setImage(self, image):
        """Set optional header banner image."""
        self.imageLabel.setImage(image)
        if image is None or self.imageLabel.isNull():
            self.imageLabel.hide()
        else:
            self.imageLabel.scaledToWidth(max(300, self.widget.minimumWidth()))
            self.imageLabel.show()

    def setClosable(self, closable: bool):
        """Toggle close button and mask-click dismissal."""
        self._isClosable = bool(closable)
        self.closeButton.setVisible(self._isClosable)
        self.setClosableOnMaskClicked(self._isClosable)

    def isClosable(self) -> bool:
        """Return whether the dialog can be dismissed via close button or mask."""
        return self._isClosable

    def setButtonsVisible(self, visible: bool):
        """Show or hide the bottom confirmation button row."""
        self.buttonGroup.setVisible(bool(visible))

    def addWidget(self, widget: QWidget, stretch: int = 0, alignment=Qt.AlignmentFlag(0)):
        """Add a custom widget inside the dialog content layout."""
        self.viewLayout.addWidget(widget, stretch, alignment)

    def positionNearTarget(self, target: Union[QWidget, QPoint]):
        """Position dialog window near the given target widget or global QPoint."""
        self.adjustSize()
        rect = getCurrentScreenGeometry()
        sz = self.sizeHint()
        if isinstance(target, QWidget):
            anchor = target.mapToGlobal(QPoint(target.width() // 2, target.height() + 8))
            x = anchor.x() - sz.width() // 2
            y = anchor.y()
            if y + sz.height() > rect.bottom():
                y = target.mapToGlobal(QPoint(0, 0)).y() - sz.height() - 8
        else:
            x, y = target.x(), target.y()
        x = max(rect.left(), min(x, rect.right() - sz.width()))
        y = max(rect.top(), min(y, rect.bottom() - sz.height()))
        self.move(x, y)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key_Escape:
            if self._isClosable:
                self.reject()
                e.accept()
                return
            e.ignore()
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.buttonGroup.isVisible():
            if self.yesButton.isEnabled():
                self.accept()
                e.accept()
                return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        if not self._closedEmitted:
            self._closedEmitted = True
            self.closed.emit()
        super().closeEvent(e)

    def _onDone(self, code):
        if not self._closedEmitted:
            self._closedEmitted = True
            self.closed.emit()
        super()._onDone(code)

    def showEvent(self, e):
        self._closedEmitted = False
        super().showEvent(e)
        if self._target is not None:
            self.positionNearTarget(self._target)

    @classmethod
    def create(
        cls,
        title: str,
        content: str,
        icon: Optional[Union[FluentIconBase, QIcon, str]] = None,
        image=None,
        isClosable: bool = True,
        target: Optional[Union[QWidget, QPoint]] = None,
        parent: Optional[QWidget] = None,
        **kwargs,
    ) -> "FlyoutDialog":
        """Create and show a FlyoutDialog anchored near target (or centered in parent)."""
        dlg = cls(
            title=title,
            content=content,
            icon=icon,
            image=image,
            isClosable=isClosable,
            parent=parent,
            target=target,
            **kwargs,
        )
        dlg.show()
        return dlg


class TopNavigationDialog(MaskDialogBase):
    """Fluent modal dialog with a TopNavigationBar switching pages in a QStackedWidget."""

    currentChanged = Signal(int)

    def __init__(
        self,
        title: str = "",
        parent: Optional[QWidget] = None,
        *,
        showButtons: bool = True,
        yesText: str = "确定",
        cancelText: str = "取消",
    ):
        """Initialize TopNavigationDialog.

        Parameters
        ----------
        title: str, default ""
            Optional dialog title displayed above the top navigation bar.
        parent: QWidget, optional
            Parent widget.
        showButtons: bool, default True
            Whether to show the bottom OK/Cancel button bar.
        yesText: str, default "确定"
            Label for the confirm button.
        cancelText: str, default "取消"
            Label for the cancel button.
        """
        super().__init__(parent=parent)
        self._routeKeys: Dict[str, QWidget] = {}
        self.setClosableOnMaskClicked(True)
        self.setAccessibleName(title or "顶部导航对话框")

        self.widget.setMinimumSize(560, 400)
        self.widget.resize(680, 460)

        self.vBoxLayout = QVBoxLayout(self.widget)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(0)

        # Title bar row
        self.headerBar = QWidget(self.widget)
        self.headerLayout = QHBoxLayout(self.headerBar)
        self.headerLayout.setContentsMargins(20, 12, 12, 4)
        self.headerLayout.setSpacing(8)
        self.titleLabel = QLabel(title, self.headerBar)
        self.titleLabel.setFont(getFont(designMetric("dialogTitleFontSize", widget=self, default=16)))
        self.closeButton = TransparentToolButton(FluentIcon.CLOSE, self.headerBar)
        self.closeButton.setFixedSize(30, 30)
        self.closeButton.setIconSize(QSize(12, 12))
        self.closeButton.setToolTip(self.tr("Close"))
        self.closeButton.setAccessibleName("关闭")
        self.closeButton.clicked.connect(self.reject)
        self.headerLayout.addWidget(self.titleLabel, 1)
        self.headerLayout.addWidget(self.closeButton, 0)
        self.headerBar.setVisible(bool(title))

        # Top navigation bar
        self.navigationBar = TopNavigationBar(self.widget, showReturnButton=False)
        self.navigationBar.setIndicatorAnimationEnabled(False)

        # Stacked content
        self.stackedWidget = QStackedWidget(self.widget)
        self.stackedWidget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.stackedWidget.currentChanged.connect(self._onStackCurrentChanged)
        self.navigationBar.setStackedWidget(self.stackedWidget)

        # Bottom action buttons
        self.buttonGroup = QFrame(self.widget)
        self.buttonLayout = QHBoxLayout(self.buttonGroup)
        self.buttonLayout.setContentsMargins(20, 12, 20, 16)
        self.buttonLayout.setSpacing(10)
        self.buttonLayout.addStretch(1)

        self.cancelButton = PushButton(cancelText, self.buttonGroup)
        self.yesButton = PrimaryPushButton(yesText, self.buttonGroup)
        self.cancelButton.setMinimumWidth(84)
        self.yesButton.setMinimumWidth(84)
        self.yesButton.setDefault(True)
        self.cancelButton.clicked.connect(self.reject)
        self.yesButton.clicked.connect(self.accept)
        self.buttonLayout.addWidget(self.cancelButton)
        self.buttonLayout.addWidget(self.yesButton)
        self.buttonGroup.setVisible(bool(showButtons))

        self.vBoxLayout.addWidget(self.headerBar, 0)
        self.vBoxLayout.addWidget(self.navigationBar, 0)
        self.vBoxLayout.addWidget(self.stackedWidget, 1)
        self.vBoxLayout.addWidget(self.buttonGroup, 0)

        subscribe_material_surface(self, self._applyColors)
        self._applyColors()

    def _applyColors(self):
        self._syncPopupSurface()
        pal = self.titleLabel.palette()
        pal.setColor(self.titleLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.titleLabel.setPalette(pal)
        spec = surface_spec(self, SurfaceRole.POPUP, "normal")
        self.buttonGroup.setStyleSheet(
            f"QFrame {{ border-top: 1px solid rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()}); background: transparent; }}"
        )

    def setTitle(self, title: str):
        """Set dialog title text."""
        text = "" if title is None else str(title)
        self.titleLabel.setText(text)
        self.headerBar.setVisible(bool(text))

    def title(self) -> str:
        """Return dialog title text."""
        return self.titleLabel.text()

    def addSubInterface(
        self,
        interface: QWidget,
        icon: Union[FluentIconBase, QIcon, str],
        text: str,
        *,
        routeKey: Optional[str] = None,
        position: NavigationItemPosition = NavigationItemPosition.SCROLL,
    ):
        """Add a page and matching item in the top navigation bar.

        Parameters
        ----------
        interface: QWidget
            Page widget to show when selected.
        icon: FluentIconBase | QIcon | str
            Navigation icon.
        text: str
            Navigation label.
        routeKey: str, optional
            Unique key; defaults to ``interface.objectName()``.
        position: NavigationItemPosition
            Position slot inside the TopNavigationBar.
        """
        key = routeKey or interface.objectName()
        if not key:
            raise ValueError("The object name of `interface` or `routeKey` can't be empty string.")
        if key in self._routeKeys:
            raise ValueError(f"Duplicate route key: `{key}`")

        interface.setObjectName(key)
        self._routeKeys[key] = interface
        self.stackedWidget.addWidget(interface)
        item = self.navigationBar.addItem(
            routeKey=key,
            icon=icon,
            text=text,
            onClick=lambda _checked=False, w=interface: self.switchTo(w),
            position=position,
        )
        if self.stackedWidget.count() == 1:
            self.navigationBar.setCurrentItem(key)
            self.stackedWidget.setCurrentWidget(interface)
        return item

    def removeInterface(self, interface: QWidget, isDelete: bool = False):
        """Remove a sub-interface page and its navigation item."""
        key = interface.objectName()
        if key in self._routeKeys:
            self._routeKeys.pop(key)
        self.navigationBar.removeWidget(key)
        self.stackedWidget.removeWidget(interface)
        interface.hide()
        if isDelete:
            interface.deleteLater()
        if self.stackedWidget.count() > 0:
            cur = self.stackedWidget.currentWidget()
            if cur is not None and cur.objectName():
                self.navigationBar.setCurrentItem(cur.objectName())

    def switchTo(self, interface: QWidget):
        """Switch displayed page and top navigation highlight to interface."""
        idx = self.stackedWidget.indexOf(interface)
        if idx < 0:
            return
        self.stackedWidget.setCurrentIndex(idx)
        key = interface.objectName()
        if key:
            self.navigationBar.setCurrentItem(key)

    def currentWidget(self) -> Optional[QWidget]:
        """Return currently displayed page widget."""
        return self.stackedWidget.currentWidget()

    def currentIndex(self) -> int:
        """Return index of currently displayed page, or -1 if empty."""
        return self.stackedWidget.currentIndex()

    def setCurrentIndex(self, index: int):
        """Switch to page at index."""
        if 0 <= index < self.stackedWidget.count():
            self.switchTo(self.stackedWidget.widget(index))

    def count(self) -> int:
        """Return number of registered sub-interface pages."""
        return self.stackedWidget.count()

    def _onStackCurrentChanged(self, index: int):
        w = self.stackedWidget.widget(index)
        if w is not None and w.objectName() in self._routeKeys:
            self.navigationBar.setCurrentItem(w.objectName())
        self.currentChanged.emit(index)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key_Escape:
            self.reject()
            e.accept()
            return
        super().keyPressEvent(e)
