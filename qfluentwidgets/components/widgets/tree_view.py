# coding:utf-8
from typing import Optional
from PySide6.QtCore import Qt, QSize, QRectF, QModelIndex, QEvent
from PySide6.QtGui import QPainter, QColor, QPalette, QPainterPath
from PySide6.QtWidgets import QApplication, QTreeWidget, QStyledItemDelegate, QStyle, QTreeView, QStyleOptionViewItem, QWidget

from ...common.design_tokens import SemanticColor, semanticColor
from ...common.style_sheet import FluentStyleSheet, updateDynamicStyle, isDarkTheme, setCustomStyleSheet
from ...common.font import getFont
from ...common.color import autoFallbackThemeColor
from .check_box import CheckBoxIcon
from .line_edit import LineEdit
from .scroll_area import SmoothScrollDelegate
from .table_view import (
    _build_data_surface_cache,
    _configure_inline_editor_surface,
    _connect_theme_finished,
    _get_data_surface_cache,
    _row_color_from_cache,
    _subscribe_surface,
)


class TreeItemDelegate(QStyledItemDelegate):
    """ Tree item delegate """

    def __init__(self, parent: QTreeView):
        super().__init__(parent)
        self.lightCheckedColor = QColor()
        self.darkCheckedColor = QColor()

    def setCheckedColor(self, light, dark):
        """ set the color of indicator in checked status

        Parameters
        ----------
        light, dark: str | QColor | Qt.GlobalColor
            color in light/dark theme mode
        """
        self.lightCheckedColor = QColor(light)
        self.darkCheckedColor = QColor(dark)
        self.parent().viewport().update()

    def createEditor(self, parent, option, index):
        lineEdit = LineEdit(parent)
        lineEdit.setProperty("transparent", False)
        lineEdit.setStyle(QApplication.style())
        lineEdit.setText(str(index.data(Qt.EditRole) or option.text or ""))
        lineEdit.setClearButtonEnabled(True)
        _configure_inline_editor_surface(lineEdit)
        return lineEdit

    def paint(self, painter, option, index):
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing)

        bg_role = index.data(Qt.ItemDataRole.BackgroundRole)
        has_state = bool(option.state & (QStyle.State_Selected | QStyle.State_MouseOver))
        if bg_role or has_state:
            painter.save()
            painter.setPen(Qt.NoPen)
            self._drawBackground(painter, option, index)
            if has_state:
                self._drawIndicator(painter, option, index)
            painter.restore()

        super().paint(painter, option, index)

        if index.data(Qt.CheckStateRole) is not None:
            self._drawCheckBox(painter, option, index)

    def _drawBackground(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        bg_role = index.data(Qt.ItemDataRole.BackgroundRole)
        if bg_role:
            painter.setBrush(bg_role)
        else:
            is_selected = bool(option.state & QStyle.State_Selected)
            is_hover = bool(option.state & QStyle.State_MouseOver)
            row_color = _row_color_from_cache(
                _get_data_surface_cache(self.parent()),
                is_selected=is_selected,
                is_pressed=False,
                is_hover=is_hover,
                is_alternate=False,
            )
            if row_color is None or row_color.alpha() <= 0:
                return
            painter.setBrush(row_color)

        column = index.column()
        lastColumn = self.parent().header().count() - 1

        radius = 4.0
        path = QPainterPath()

        rect = QRectF(option.rect)
        rect.setTop(option.rect.y() + 2)
        rect.setHeight(option.rect.height() - 4)

        if column == 0:
            rect.setX(4)

        if column == 0 and column == lastColumn:
            path.addRoundedRect(rect, radius, radius)
        elif column == 0:
            path.moveTo(rect.right(), rect.top())
            path.lineTo(rect.right(), rect.bottom())
            path.lineTo(rect.x() + radius, rect.bottom())
            path.arcTo(rect.x(), rect.bottom() - 2 * radius, 2 * radius, 2 * radius, 270, -90)
            path.lineTo(rect.x(), rect.top() + radius)
            path.arcTo(rect.x(), rect.top(), 2 * radius, 2 * radius, 180, -90)
            path.closeSubpath()
        elif column == lastColumn:
            path.moveTo(rect.x(), rect.top())
            path.lineTo(rect.right() - radius, rect.top())
            path.arcTo(rect.right() - 2 * radius, rect.top(), 2 * radius, 2 * radius, 90, -90)
            path.lineTo(rect.right(), rect.bottom() - radius)
            path.arcTo(rect.right() - 2 * radius, rect.bottom() - 2 * radius, 2 * radius, 2 * radius, 0, -90)
            path.lineTo(rect.x(), rect.bottom())
            path.closeSubpath()
        else:
            path.addRect(rect)

        painter.drawPath(path)

    def _drawIndicator(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        h = option.rect.height() - 4

        if option.state & QStyle.State_Selected and self.parent().horizontalScrollBar().value() == 0:
            cache = _get_data_surface_cache(self.parent())
            if (
                not self.lightCheckedColor.isValid()
                and not self.darkCheckedColor.isValid()
                and cache["hc"]
            ):
                color = cache["focusRing"]
            else:
                color = autoFallbackThemeColor(self.lightCheckedColor, self.darkCheckedColor)
            painter.setBrush(color)
            painter.drawRoundedRect(4, 9+option.rect.y(), 3, h - 13, 1.5, 1.5)

    def _drawCheckBox(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.save()
        checkState = Qt.CheckState(index.data(Qt.ItemDataRole.CheckStateRole))

        isDark = isDarkTheme()

        r = 4.5
        x = option.rect.x() + 23
        y = option.rect.center().y() - 9
        rect = QRectF(x, y, 19, 19)

        if checkState == Qt.CheckState.Unchecked:
            painter.setBrush(QColor(0, 0, 0, 26)
                             if isDark else QColor(0, 0, 0, 6))
            painter.setPen(QColor(255, 255, 255, 142)
                           if isDark else QColor(0, 0, 0, 122))
            painter.drawRoundedRect(rect, r, r)
        else:
            color = autoFallbackThemeColor(self.lightCheckedColor, self.darkCheckedColor)
            painter.setPen(color)
            painter.setBrush(color)
            painter.drawRoundedRect(rect, r, r)

            if checkState == Qt.CheckState.Checked:
                CheckBoxIcon.ACCEPT.render(painter, rect)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, rect)

        painter.restore()


    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)

        # font
        option.font = index.data(Qt.FontRole) or getFont(13)

        # text color from per-view cache
        textColor = _get_data_surface_cache(self.parent())["text"]
        textBrush = index.data(Qt.ForegroundRole)
        if textBrush is not None:
            textColor = textBrush.color()

        option.palette.setColor(QPalette.Text, textColor)
        option.palette.setColor(QPalette.HighlightedText, textColor)


class TreeViewBase:
    """ Tree view base class """

    def _initView(self):
        self.scrollDelagate = SmoothScrollDelegate(self)

        self.header().setHighlightSections(False)
        self.header().setDefaultAlignment(Qt.AlignCenter)

        self.setItemDelegate(TreeItemDelegate(self))
        self.setIconSize(QSize(16, 16))
        self.setMouseTracking(True)

        FluentStyleSheet.TREE_VIEW.apply(self)
        updateDynamicStyle(self)
        _subscribe_surface(self, self._applySurfaceTokens)
        _connect_theme_finished(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def _applySurfaceTokens(self):
        try:
            self._fluentDataSurfaceCache = None
            cache = _build_data_surface_cache(self)
            self._fluentDataSurfaceCache = cache
            bg = cache["normal"]
            fg = cache["textPrimary"]
            alt = cache["altBase"]
            sel = cache["selected"]
            pal = self.palette()
            pal.setColor(QPalette.Base, bg)
            pal.setColor(QPalette.Window, bg)
            pal.setColor(QPalette.AlternateBase, alt)
            pal.setColor(QPalette.Text, fg)
            pal.setColor(QPalette.HighlightedText, fg)
            pal.setColor(QPalette.Highlight, sel)
            self.setPalette(pal)
            vp = self.viewport()
            if vp is not None:
                vp.setPalette(pal)
                vp.setAutoFillBackground(True)
                vp.update()
            hdr = self.header()
            if hdr is not None and hdr.viewport() is not None:
                hdr.viewport().update()
        except RuntimeError:
            pass

    def showEvent(self, e):
        QTreeView.showEvent(self, e)
        _subscribe_surface(self, self._applySurfaceTokens)
        _connect_theme_finished(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def changeEvent(self, e):
        QTreeView.changeEvent(self, e)
        if e is not None and e.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if e.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applySurfaceTokens)
            self._applySurfaceTokens()

    def setCheckedColor(self, light, dark):
        """ set the color in checked status

        Parameters
        ----------
        light, dark: str | QColor | Qt.GlobalColor
            color in light/dark theme mode
        """
        self.itemDelegate().setCheckedColor(light, dark)

    def drawBranches(self, painter, rect, index):
        rect.moveLeft(15)
        return QTreeView.drawBranches(self, painter, rect, index)

    def setBorderVisible(self, isVisible: bool):
        """ set the visibility of border """
        self.setProperty("isBorderVisible", isVisible)
        updateDynamicStyle(self)

    def setBorderRadius(self, radius: int):
        """ set the radius of border """
        qss = f"QTreeView{{border-radius: {radius}px}}"
        setCustomStyleSheet(self, qss, qss)


class TreeWidget(TreeViewBase, QTreeWidget):
    """ Tree widget """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._initView()

    def viewportEvent(self, event):
        """
        Catch the click event to override the item "expand/collapse" function which is
        still called in the place it was before moving the branches in the drawBranches method.
        """
        if event.type() != QEvent.Type.MouseButtonPress:
            return super().viewportEvent(event)

        index = self.indexAt(event.pos())
        item = self.itemFromIndex(index)

        if item is None:
            return super().viewportEvent(event)

        level = 0
        while item.parent() is not None:
            item = item.parent()
            level += 1

        indent = level * self.indentation() + 20
        if event.pos().x() > indent and event.pos().x() < indent + 10:
            if self.isExpanded(index):
                self.collapse(index)
            else:
                self.expand(index)

        return super().viewportEvent(event)


class TreeView(TreeViewBase, QTreeView):
    """ Tree view """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._initView()

    def viewportEvent(self, event):
        """
        Catch the click event to override the item "expand/collapse" function which is
        still called in the place it was before moving the branches in the drawBranches method.
        """
        if event.type() != QEvent.Type.MouseButtonPress:
            return super().viewportEvent(event)

        index = self.indexAt(event.pos())
        if not index.isValid():
            return super().viewportEvent(event)

        level = 0
        currentIndex = index
        while currentIndex.parent().isValid():
            currentIndex = currentIndex.parent()
            level += 1

        indent = level * self.indentation() + 20
        if event.pos().x() > indent and event.pos().x() < indent + 10:
            if self.isExpanded(index):
                self.collapse(index)
            else:
                self.expand(index)

        return super().viewportEvent(event)
