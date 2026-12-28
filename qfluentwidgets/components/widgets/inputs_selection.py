# coding:utf-8
"""Selection and range input controls.

Provides:
- ``Chip``: checkable and/or closable filter chip.
- ``SubtitleCheckBox``: check box displaying a primary title and secondary subtitle.
- ``SubtitleRadioButton``: radio button displaying a primary title and secondary subtitle.
- ``RangeSlider``: dual-handle horizontal/vertical slider whose handles never cross.
"""
from typing import Optional, Tuple, Union

from PySide6.QtCore import (
    Property,
    QEvent,
    QPointF,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QRadioButton,
    QSizePolicy,
    QWidget,
)

from ...common.color import autoFallbackThemeColor
from ...common.font import getFont, setFont
from ...common.icon import FluentIconBase, drawIcon, isDarkTheme
from ...common.material_surface import (
    SurfaceRole,
    SurfaceState,
    control_state_spec,
    is_high_contrast,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ...common.overload import singledispatchmethod
from ...common.style_sheet import ThemeColor, themeColor
from .check_box import CheckBoxIcon


class _ChipCloseButton(QAbstractButton):
    """Inline close button rendered inside a closable Chip."""

    def __init__(self, chip: "Chip"):
        super().__init__(chip)
        self._chip = chip
        self._hovered = False
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.tr("Remove"))
        self.setAccessibleName(self.tr("Remove chip"))
        self.setFixedSize(16, 16)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(self.rect())
        fg = self._chip._foregroundColor()

        if self.isEnabled() and (self.isDown() or self._hovered):
            is_dark = isDarkTheme()
            if self._chip.isChecked():
                alpha = 70 if self.isDown() else 45
                bg = QColor(0, 0, 0, alpha) if is_dark else QColor(255, 255, 255, alpha + 20)
            else:
                alpha = 36 if self.isDown() else 22
                bg = QColor(255, 255, 255, alpha) if is_dark else QColor(0, 0, 0, alpha)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawEllipse(rect.adjusted(1, 1, -1, -1))

        if not self.isEnabled():
            painter.setOpacity(0.4)

        cx, cy = rect.center().x(), rect.center().y()
        arm = 3.2
        pen = QPen(fg, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx - arm, cy - arm), QPointF(cx + arm, cy + arm))
        painter.drawLine(QPointF(cx - arm, cy + arm), QPointF(cx + arm, cy - arm))


class Chip(QWidget):
    """Compact filter chip supporting optional checkable state, icon, and close button.

    Signals
    -------
    clicked()
        Emitted when the chip is activated via mouse click or keyboard.
    toggled(bool)
        Emitted when the checked state changes on a checkable chip.
    closed()
        Emitted when the chip's close button is clicked or Delete/Backspace is pressed.
    """

    clicked = Signal()
    toggled = Signal(bool)
    closed = Signal()

    @singledispatchmethod
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._text = ""
        self._icon: Optional[Union[str, QIcon, FluentIconBase]] = None
        self._checkable = True
        self._checked = False
        self._closable = False
        self._isHover = False
        self._isPressed = False
        self._iconSize = QSize(14, 14)
        self._lightCheckedColor = QColor()
        self._darkCheckedColor = QColor()
        self._borderRadius: Optional[float] = None
        self._userData = None

        self.closeButton = _ChipCloseButton(self)
        self.closeButton.clicked.connect(self._onCloseClicked)
        self.closeButton.setVisible(False)

        setFont(self, 13)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedHeight(28)
        self._layoutCloseButton()
        subscribe_material_surface(self, self.update)

    @__init__.register
    def _(
        self,
        text: str,
        parent: Optional[QWidget] = None,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        closable: bool = False,
        checkable: bool = True,
        checked: bool = False,
    ):
        self.__init__(parent=parent)
        self.setText(text)
        if icon is not None:
            self.setIcon(icon)
        self.setCheckable(checkable)
        self.setClosable(closable)
        if checkable and checked:
            self.setChecked(True)

    @__init__.register
    def _(
        self,
        icon: FluentIconBase,
        text: str,
        parent: Optional[QWidget] = None,
        closable: bool = False,
    ):
        self.__init__(text, parent, icon=icon, closable=closable)

    def text(self) -> str:
        """Return the chip label text."""
        return self._text

    def setText(self, text: str):
        """Set the chip label text."""
        text = "" if text is None else str(text)
        if text == self._text:
            return
        self._text = text
        self.setAccessibleName(text)
        self.updateGeometry()
        self._layoutCloseButton()
        self.update()

    def icon(self) -> Optional[Union[str, QIcon, FluentIconBase]]:
        """Return the configured icon, if any."""
        return self._icon

    def setIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        """Set the optional leading icon."""
        self._icon = icon
        self.updateGeometry()
        self._layoutCloseButton()
        self.update()

    def iconSize(self) -> QSize:
        """Return the logical icon size."""
        return QSize(self._iconSize)

    def setIconSize(self, size: QSize):
        """Set the logical icon size."""
        self._iconSize = QSize(size)
        self.updateGeometry()
        self.update()

    def userData(self):
        """Return arbitrary user data attached to the chip."""
        return self._userData

    def setUserData(self, data):
        """Attach arbitrary user data to the chip."""
        self._userData = data

    def isCheckable(self) -> bool:
        """Return whether the chip toggles checked state when clicked."""
        return self._checkable

    def setCheckable(self, checkable: bool):
        """Enable or disable checkable toggle behavior."""
        checkable = bool(checkable)
        if checkable == self._checkable:
            return
        self._checkable = checkable
        if not checkable and self._checked:
            self._checked = False
            self.toggled.emit(False)
        self.update()

    def isChecked(self) -> bool:
        """Return whether the chip is currently checked/selected."""
        return self._checked

    def setChecked(self, checked: bool):
        """Set the chip checked state if checkable."""
        checked = bool(checked)
        if not self._checkable:
            return
        if checked == self._checked:
            return
        self._checked = checked
        self.toggled.emit(self._checked)
        self.update()

    def toggle(self):
        """Invert the checked state when checkable."""
        if self._checkable:
            self.setChecked(not self._checked)

    def isClosable(self) -> bool:
        """Return whether the chip displays a close button."""
        return self._closable

    def setClosable(self, closable: bool):
        """Show or hide the inline close button."""
        closable = bool(closable)
        if closable == self._closable:
            return
        self._closable = closable
        self.closeButton.setVisible(closable)
        self.closeButton.setEnabled(self.isEnabled() and closable)
        self.updateGeometry()
        self._layoutCloseButton()
        self.update()

    def setCheckedColor(self, light: Union[str, QColor, Qt.GlobalColor], dark: Union[str, QColor, Qt.GlobalColor]):
        """Set custom background colors when the chip is checked."""
        self._lightCheckedColor = QColor(light)
        self._darkCheckedColor = QColor(dark)
        self.update()

    def setBorderRadius(self, radius: Optional[float]):
        """Set explicit border radius in logical pixels, or None for pill shape."""
        self._borderRadius = radius
        self.update()

    def borderRadius(self) -> float:
        """Return the effective border radius in logical pixels."""
        if self._borderRadius is not None:
            return float(self._borderRadius)
        return self.height() / 2.0

    def _onCloseClicked(self):
        if self.isEnabled() and self._closable:
            self.closed.emit()

    def _layoutCloseButton(self):
        if not self._closable:
            return
        btn = self.closeButton
        x = self.width() - btn.width() - 6
        y = (self.height() - btn.height()) // 2
        btn.move(max(0, x), max(0, y))

    def _hasIcon(self) -> bool:
        if self._icon is None:
            return False
        if isinstance(self._icon, QIcon):
            return not self._icon.isNull()
        return True

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        w = 12  # left padding
        if self._hasIcon():
            w += self._iconSize.width() + (6 if self._text else 0)
        if self._text:
            w += fm.horizontalAdvance(self._text)
        if self._closable:
            w += 6 + self.closeButton.width() + 6
        else:
            w += 12
        h = max(28, fm.height() + 10)
        return QSize(max(w, h), h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layoutCloseButton()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.closeButton.setEnabled(self.isEnabled() and self._closable)
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if self.isEnabled() else Qt.CursorShape.ArrowCursor
            )
            self.update()
        elif event.type() == QEvent.Type.FontChange:
            self.updateGeometry()
            self._layoutCloseButton()

    def enterEvent(self, event):
        self._isHover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._isPressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self._isPressed:
            self._isPressed = False
            inside = self.rect().contains(event.position().toPoint())
            self.update()
            if inside and self.isEnabled():
                if self._checkable:
                    self.toggle()
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        key = event.key()
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._checkable:
                self.toggle()
            self.clicked.emit()
            event.accept()
            return
        if self._closable and key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.closed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def _backgroundColor(self) -> QColor:
        is_dark = isDarkTheme()
        if is_high_contrast(self):
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self._isHover,
                pressed=self._isPressed,
                focused=self.hasFocus(),
                selected=self._checked,
                disabled=not self.isEnabled(),
            )
            return spec.accent if (self._checked and self.isEnabled()) else spec.background

        if not self.isEnabled():
            if self._checked:
                return QColor(255, 255, 255, 42) if is_dark else QColor(0, 0, 0, 38)
            return QColor(255, 255, 255, 10) if is_dark else QColor(0, 0, 0, 8)

        if self._checked:
            if self._lightCheckedColor.isValid() or self._darkCheckedColor.isValid():
                base = autoFallbackThemeColor(self._lightCheckedColor, self._darkCheckedColor)
                if self._isPressed:
                    return base.darker(112)
                if self._isHover:
                    return base.lighter(108)
                return base
            if self._isPressed:
                return ThemeColor.DARK_2.color() if is_dark else ThemeColor.LIGHT_2.color()
            if self._isHover:
                return ThemeColor.DARK_1.color() if is_dark else ThemeColor.LIGHT_1.color()
            return themeColor()

        if self._isPressed:
            return QColor(255, 255, 255, 24) if is_dark else QColor(0, 0, 0, 22)
        if self._isHover:
            return QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 14)
        return QColor(255, 255, 255, 11) if is_dark else QColor(0, 0, 0, 7)

    def _borderColor(self) -> QColor:
        is_dark = isDarkTheme()
        if is_high_contrast(self):
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self._isHover,
                pressed=self._isPressed,
                focused=self.hasFocus(),
                selected=self._checked,
                disabled=not self.isEnabled(),
            )
            return spec.border

        if self._checked:
            return QColor(0, 0, 0, 0)
        if not self.isEnabled():
            return QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 18)
        if self._isHover:
            return QColor(255, 255, 255, 50) if is_dark else QColor(0, 0, 0, 42)
        return QColor(255, 255, 255, 32) if is_dark else QColor(0, 0, 0, 28)

    def _foregroundColor(self) -> QColor:
        is_dark = isDarkTheme()
        if not self.isEnabled():
            return QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
        if self._checked:
            bg = self._backgroundColor()
            luma = 0.299 * bg.red() + 0.587 * bg.green() + 0.114 * bg.blue()
            return QColor(0, 0, 0) if luma > 150 else QColor(255, 255, 255)
        return QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )

        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        radius = min(self.borderRadius(), rect.height() / 2.0)

        border = self._borderColor()
        painter.setBrush(self._backgroundColor())
        if border.alpha() > 0:
            painter.setPen(QPen(border, 1.0))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, radius, radius)

        fg = self._foregroundColor()
        x = 12.0
        if self._hasIcon():
            iy = (self.height() - self._iconSize.height()) / 2.0
            icon_rect = QRectF(x, iy, self._iconSize.width(), self._iconSize.height())
            painter.save()
            if not self.isEnabled():
                painter.setOpacity(0.4)
            if isinstance(self._icon, FluentIconBase):
                self._icon.render(painter, icon_rect, fill=fg.name())
            else:
                drawIcon(self._icon, painter, icon_rect)
            painter.restore()
            x += self._iconSize.width() + 6.0

        right_pad = (self.closeButton.width() + 10.0) if self._closable else 12.0
        text_rect = QRectF(x, 0, max(0.0, self.width() - x - right_pad), self.height())
        if self._text:
            painter.setFont(self.font())
            painter.setPen(fg)
            fm = self.fontMetrics()
            elided = fm.elidedText(self._text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
            painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), elided)

        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, radius)

    text_ = Property(str, text, setText)
    checked_ = Property(bool, isChecked, setChecked)
    closable_ = Property(bool, isClosable, setClosable)


class SubtitleCheckBox(QCheckBox):
    """Fluent check box displaying a primary title line and a secondary subtitle line."""

    @singledispatchmethod
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._subtitle = ""
        self._isHover = False
        self._isPressed = False
        self._lightCheckedColor = QColor()
        self._darkCheckedColor = QColor()
        self._indicatorSize = 18
        self._spacing = 10
        self._subtitleGap = 2
        self._subtitleFont = getFont(12)

        setFont(self, 14)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        subscribe_material_surface(self, self.update)

    @__init__.register
    def _(self, text: str, subtitle: str = "", parent: Optional[QWidget] = None):
        self.__init__(parent=parent)
        self.setText(text)
        self.setSubtitle(subtitle)

    def subtitle(self) -> str:
        """Return the secondary subtitle text."""
        return self._subtitle

    def setSubtitle(self, subtitle: str):
        """Set the secondary subtitle text."""
        subtitle = "" if subtitle is None else str(subtitle)
        if subtitle == self._subtitle:
            return
        self._subtitle = subtitle
        self.updateGeometry()
        self.update()

    def setCheckedColor(self, light: Union[str, QColor, Qt.GlobalColor], dark: Union[str, QColor, Qt.GlobalColor]):
        """Set custom indicator color when checked in light/dark themes."""
        self._lightCheckedColor = QColor(light)
        self._darkCheckedColor = QColor(dark)
        self.update()

    def setSubtitleFont(self, font: QFont):
        """Set the font used for rendering the subtitle line."""
        self._subtitleFont = QFont(font)
        self.updateGeometry()
        self.update()

    def subtitleFont(self) -> QFont:
        """Return the font used for rendering the subtitle line."""
        return QFont(self._subtitleFont)

    def sizeHint(self) -> QSize:
        title_fm = self.fontMetrics()
        sub_fm = QFontMetrics(self._subtitleFont)
        text_w = max(title_fm.horizontalAdvance(self.text()), sub_fm.horizontalAdvance(self._subtitle))
        text_h = title_fm.height() + (self._subtitleGap + sub_fm.height() if self._subtitle else 0)
        w = self._indicatorSize + self._spacing + text_w + 8
        h = max(self._indicatorSize + 8, text_h + 8)
        return QSize(w, h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def enterEvent(self, event):
        self._isHover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._isPressed = True
        super().mousePressEvent(event)
        self.update()

    def mouseReleaseEvent(self, event):
        self._isPressed = False
        super().mouseReleaseEvent(event)
        self.update()

    def _indicatorColors(self) -> Tuple[QColor, QColor]:
        is_dark = isDarkTheme()
        checked = self.checkState() != Qt.CheckState.Unchecked
        if is_high_contrast(self):
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self._isHover,
                pressed=self._isPressed,
                selected=checked,
                disabled=not self.isEnabled(),
            )
            bg = spec.accent if (checked and self.isEnabled()) else spec.background
            return bg, spec.border

        if not self.isEnabled():
            if checked:
                c = QColor(255, 255, 255, 41) if is_dark else QColor(0, 0, 0, 56)
                return c, QColor(0, 0, 0, 0)
            return QColor(0, 0, 0, 0), QColor(255, 255, 255, 41) if is_dark else QColor(0, 0, 0, 56)

        if checked:
            has_custom = self._lightCheckedColor.isValid() or self._darkCheckedColor.isValid()
            if has_custom:
                base = autoFallbackThemeColor(self._lightCheckedColor, self._darkCheckedColor)
                color = base.darker(110) if self._isPressed else (base.lighter(108) if self._isHover else base)
            elif self._isPressed:
                color = ThemeColor.DARK_2.color() if is_dark else ThemeColor.LIGHT_2.color()
            elif self._isHover:
                color = ThemeColor.DARK_1.color() if is_dark else ThemeColor.LIGHT_1.color()
            else:
                color = themeColor()
            return color, color

        if self._isPressed:
            bg = QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 31)
            border = QColor(255, 255, 255, 40) if is_dark else QColor(0, 0, 0, 69)
        elif self._isHover:
            bg = QColor(255, 255, 255, 11) if is_dark else QColor(0, 0, 0, 13)
            border = QColor(255, 255, 255, 141) if is_dark else QColor(0, 0, 0, 143)
        else:
            bg = QColor(0, 0, 0, 26) if is_dark else QColor(0, 0, 0, 6)
            border = QColor(255, 255, 255, 141) if is_dark else QColor(0, 0, 0, 122)
        return bg, border

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

        is_dark = isDarkTheme()
        title_fm = self.fontMetrics()
        sub_fm = QFontMetrics(self._subtitleFont)
        has_sub = bool(self._subtitle)
        block_h = title_fm.height() + (self._subtitleGap + sub_fm.height() if has_sub else 0)
        top_y = (self.height() - block_h) / 2.0

        # Align indicator with the center of the title line
        ind_y = top_y + max(0.0, (title_fm.height() - self._indicatorSize) / 2.0)
        ind_rect = QRectF(2.0, ind_y, self._indicatorSize, self._indicatorSize)

        bg, border = self._indicatorColors()
        bw = 2.0 if is_high_contrast(self) else 1.0
        painter.setPen(QPen(border, bw) if border.alpha() > 0 else Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(ind_rect, 4.5, 4.5)

        if self.checkState() != Qt.CheckState.Unchecked:
            painter.save()
            if not self.isEnabled():
                painter.setOpacity(0.8)
            if self.checkState() == Qt.CheckState.Checked:
                CheckBoxIcon.ACCEPT.render(painter, ind_rect)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, ind_rect)
            painter.restore()

        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, 4.5, ind_rect.adjusted(-2, -2, 2, 2))

        text_x = ind_rect.right() + self._spacing
        text_w = max(0.0, self.width() - text_x - 2.0)

        if not self.isEnabled():
            title_color = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            sub_color = QColor(255, 255, 255, 68) if is_dark else QColor(0, 0, 0, 68)
        else:
            title_color = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)
            sub_color = QColor(255, 255, 255, 168) if is_dark else QColor(0, 0, 0, 145)

        painter.setFont(self.font())
        painter.setPen(title_color)
        title_rect = QRectF(text_x, top_y, text_w, title_fm.height())
        painter.drawText(
            title_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            title_fm.elidedText(self.text(), Qt.TextElideMode.ElideRight, int(text_w)),
        )

        if has_sub:
            painter.setFont(self._subtitleFont)
            painter.setPen(sub_color)
            sub_rect = QRectF(text_x, title_rect.bottom() + self._subtitleGap, text_w, sub_fm.height())
            painter.drawText(
                sub_rect,
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                sub_fm.elidedText(self._subtitle, Qt.TextElideMode.ElideRight, int(text_w)),
            )

    subtitle_ = Property(str, subtitle, setSubtitle)


class SubtitleRadioButton(QRadioButton):
    """Fluent radio button displaying a primary title line and a secondary subtitle line."""

    @singledispatchmethod
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._subtitle = ""
        self._isHover = False
        self._lightIndicatorColor = QColor()
        self._darkIndicatorColor = QColor()
        self._indicatorRadius = 9.5
        self._spacing = 10
        self._subtitleGap = 2
        self._subtitleFont = getFont(12)

        setFont(self, 14)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        subscribe_material_surface(self, self.update)

    @__init__.register
    def _(self, text: str, subtitle: str = "", parent: Optional[QWidget] = None):
        self.__init__(parent=parent)
        self.setText(text)
        self.setSubtitle(subtitle)

    def subtitle(self) -> str:
        """Return the secondary subtitle text."""
        return self._subtitle

    def setSubtitle(self, subtitle: str):
        """Set the secondary subtitle text."""
        subtitle = "" if subtitle is None else str(subtitle)
        if subtitle == self._subtitle:
            return
        self._subtitle = subtitle
        self.updateGeometry()
        self.update()

    def setIndicatorColor(self, light: Union[str, QColor, Qt.GlobalColor], dark: Union[str, QColor, Qt.GlobalColor]):
        """Set custom outer ring color when checked in light/dark themes."""
        self._lightIndicatorColor = QColor(light)
        self._darkIndicatorColor = QColor(dark)
        self.update()

    def setSubtitleFont(self, font: QFont):
        """Set the font used for rendering the subtitle line."""
        self._subtitleFont = QFont(font)
        self.updateGeometry()
        self.update()

    def subtitleFont(self) -> QFont:
        """Return the font used for rendering the subtitle line."""
        return QFont(self._subtitleFont)

    def sizeHint(self) -> QSize:
        title_fm = self.fontMetrics()
        sub_fm = QFontMetrics(self._subtitleFont)
        text_w = max(title_fm.horizontalAdvance(self.text()), sub_fm.horizontalAdvance(self._subtitle))
        text_h = title_fm.height() + (self._subtitleGap + sub_fm.height() if self._subtitle else 0)
        d = int(round(self._indicatorRadius * 2))
        w = d + self._spacing + text_w + 10
        h = max(d + 8, text_h + 8)
        return QSize(w, h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def enterEvent(self, event):
        self._isHover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self.update()
        super().leaveEvent(event)

    def _drawCircle(
        self,
        painter: QPainter,
        center: QPointF,
        radius: float,
        thickness: float,
        border_color: QColor,
        fill_color: QColor,
    ):
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.WindingFill)
        path.addEllipse(QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius))

        ir = max(0.0, radius - thickness)
        inner_path = QPainterPath()
        inner_path.addEllipse(QRectF(center.x() - ir, center.y() - ir, 2 * ir, 2 * ir))

        ring = path.subtracted(inner_path)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(ring, border_color)
        painter.fillPath(inner_path, fill_color)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

        is_dark = isDarkTheme()
        title_fm = self.fontMetrics()
        sub_fm = QFontMetrics(self._subtitleFont)
        has_sub = bool(self._subtitle)
        block_h = title_fm.height() + (self._subtitleGap + sub_fm.height() if has_sub else 0)
        top_y = (self.height() - block_h) / 2.0

        r = self._indicatorRadius
        center = QPointF(r + 2.0, top_y + title_fm.height() / 2.0)

        if is_high_contrast(self):
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self._isHover,
                pressed=self.isDown(),
                selected=self.isChecked(),
                disabled=not self.isEnabled(),
            )
            if self.isChecked():
                border = spec.accent if self.isEnabled() else spec.border
                filled = Qt.GlobalColor.black if spec.dark else Qt.GlobalColor.white
                self._drawCircle(painter, center, r, 4.0 if (self._isHover and not self.isDown()) else 5.0, border, filled)
            else:
                self._drawCircle(painter, center, r, 2.0, spec.border, spec.background)
        elif self.isChecked():
            if self.isEnabled():
                if self._lightIndicatorColor.isValid() or self._darkIndicatorColor.isValid():
                    border = autoFallbackThemeColor(self._lightIndicatorColor, self._darkIndicatorColor)
                else:
                    border = themeColor()
            else:
                border = QColor(255, 255, 255, 40) if is_dark else QColor(0, 0, 0, 55)
            filled = Qt.GlobalColor.black if is_dark else Qt.GlobalColor.white
            thickness = 4.0 if (self._isHover and not self.isDown() and self.isEnabled()) else 5.0
            self._drawCircle(painter, center, r, thickness, border, filled)
        else:
            if self.isEnabled():
                if self.isDown():
                    border = QColor(255, 255, 255, 40) if is_dark else QColor(0, 0, 0, 55)
                    filled = Qt.GlobalColor.black if is_dark else Qt.GlobalColor.white
                elif self._isHover:
                    border = QColor(255, 255, 255, 153) if is_dark else QColor(0, 0, 0, 153)
                    filled = QColor(255, 255, 255, 11) if is_dark else QColor(0, 0, 0, 15)
                else:
                    border = QColor(255, 255, 255, 153) if is_dark else QColor(0, 0, 0, 153)
                    filled = QColor(0, 0, 0, 26) if is_dark else QColor(0, 0, 0, 6)
            else:
                border = QColor(255, 255, 255, 40) if is_dark else QColor(0, 0, 0, 55)
                filled = Qt.GlobalColor.transparent
            self._drawCircle(painter, center, r, 1.0, border, filled)

        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, r + 2.5, QRectF(center.x() - r - 2.5, center.y() - r - 2.5, (r + 2.5) * 2, (r + 2.5) * 2))

        text_x = center.x() + r + self._spacing
        text_w = max(0.0, self.width() - text_x - 2.0)

        if not self.isEnabled():
            title_color = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)
            sub_color = QColor(255, 255, 255, 68) if is_dark else QColor(0, 0, 0, 68)
        else:
            title_color = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)
            sub_color = QColor(255, 255, 255, 168) if is_dark else QColor(0, 0, 0, 145)

        painter.setFont(self.font())
        painter.setPen(title_color)
        title_rect = QRectF(text_x, top_y, text_w, title_fm.height())
        painter.drawText(
            title_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            title_fm.elidedText(self.text(), Qt.TextElideMode.ElideRight, int(text_w)),
        )

        if has_sub:
            painter.setFont(self._subtitleFont)
            painter.setPen(sub_color)
            sub_rect = QRectF(text_x, title_rect.bottom() + self._subtitleGap, text_w, sub_fm.height())
            painter.drawText(
                sub_rect,
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                sub_fm.elidedText(self._subtitle, Qt.TextElideMode.ElideRight, int(text_w)),
            )

    subtitle_ = Property(str, subtitle, setSubtitle)


class RangeSlider(QWidget):
    """Dual-handle range slider whose low and high handles never cross.

    Keyboard support:
    - Left/Down or Right/Up adjust the active handle by ``singleStep``.
    - PageDown/PageUp adjust the active handle by ``pageStep``.
    - Home/End move the active handle to its allowed minimum/maximum.
    - Tab toggles focus between the low and high handle when inside the slider.

    Signals
    -------
    valueChanged(int, int)
        Emitted whenever either handle value changes ``(low, high)``.
    lowValueChanged(int)
        Emitted when the lower handle value changes.
    highValueChanged(int)
        Emitted when the upper handle value changes.
    rangeChanged(int, int)
        Emitted when the slider's minimum or maximum changes.
    sliderPressed()
        Emitted when a drag begins on either handle or groove.
    sliderReleased()
        Emitted when dragging ends.
    """

    valueChanged = Signal(int, int)
    lowValueChanged = Signal(int)
    highValueChanged = Signal(int)
    rangeChanged = Signal(int, int)
    sliderPressed = Signal()
    sliderReleased = Signal()

    @singledispatchmethod
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._initRangeSlider(Qt.Orientation.Horizontal)

    @__init__.register
    def _(self, orientation: Qt.Orientation, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._initRangeSlider(orientation)

    def _initRangeSlider(self, orientation: Qt.Orientation):
        self._orientation = orientation
        self._minimum = 0
        self._maximum = 100
        self._low = 20
        self._high = 80
        self._singleStep = 1
        self._pageStep = 10
        self._minimumSpan = 0
        self._handleDiameter = 22
        self._activeHandle = 0  # 0 = low, 1 = high
        self._draggingHandle: Optional[int] = None
        self._hoverHandle: Optional[int] = None
        self._lightColor = QColor()
        self._darkColor = QColor()

        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setOrientation(orientation)
        subscribe_material_surface(self, self.update)

    # ------------------------------------------------------------------
    # Properties & public API
    # ------------------------------------------------------------------
    def orientation(self) -> Qt.Orientation:
        """Return slider orientation."""
        return self._orientation

    def setOrientation(self, orientation: Qt.Orientation):
        """Set horizontal or vertical orientation."""
        self._orientation = orientation
        if orientation == Qt.Orientation.Horizontal:
            self.setMinimumSize(64, self._handleDiameter + 4)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        else:
            self.setMinimumSize(self._handleDiameter + 4, 64)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.updateGeometry()
        self.update()

    def minimum(self) -> int:
        """Return the minimum allowed value."""
        return self._minimum

    def setMinimum(self, value: int):
        """Set the minimum allowed value."""
        self.setRange(int(value), max(int(value), self._maximum))

    def maximum(self) -> int:
        """Return the maximum allowed value."""
        return self._maximum

    def setMaximum(self, value: int):
        """Set the maximum allowed value."""
        self.setRange(min(self._minimum, int(value)), int(value))

    def setRange(self, minimum: int, maximum: int):
        """Set slider bounds and clamp current low/high values within them."""
        minimum = int(minimum)
        maximum = int(maximum)
        if minimum > maximum:
            minimum, maximum = maximum, minimum
        if minimum == self._minimum and maximum == self._maximum:
            return
        self._minimum = minimum
        self._maximum = maximum
        self.rangeChanged.emit(self._minimum, self._maximum)
        self.setValues(self._low, self._high)
        self.update()

    def minimumSpan(self) -> int:
        """Return the minimum gap enforced between low and high values."""
        return self._minimumSpan

    def setMinimumSpan(self, span: int):
        """Set the minimum gap enforced between low and high values."""
        self._minimumSpan = max(0, int(span))
        self.setValues(self._low, self._high)

    def singleStep(self) -> int:
        """Return the arrow-key increment step."""
        return self._singleStep

    def setSingleStep(self, step: int):
        """Set the arrow-key increment step."""
        self._singleStep = max(1, int(step))

    def pageStep(self) -> int:
        """Return the PageUp/PageDown increment step."""
        return self._pageStep

    def setPageStep(self, step: int):
        """Set the PageUp/PageDown increment step."""
        self._pageStep = max(1, int(step))

    def activeHandle(self) -> int:
        """Return which handle receives keyboard input (0 for low, 1 for high)."""
        return self._activeHandle

    def setActiveHandle(self, index: int):
        """Select which handle receives keyboard input (0 for low, 1 for high)."""
        idx = 0 if index <= 0 else 1
        if idx != self._activeHandle:
            self._activeHandle = idx
            self.update()

    def lowValue(self) -> int:
        """Return the lower handle value."""
        return self._low

    def highValue(self) -> int:
        """Return the upper handle value."""
        return self._high

    def values(self) -> Tuple[int, int]:
        """Return the current ``(low, high)`` tuple."""
        return (self._low, self._high)

    def setLowValue(self, value: int):
        """Set the lower handle value, clamped so it does not cross the upper handle."""
        effective_span = min(self._minimumSpan, max(0, self._maximum - self._minimum))
        upper_bound = max(self._minimum, self._high - effective_span)
        clamped = max(self._minimum, min(int(value), upper_bound))
        if clamped == self._low:
            return
        self._low = clamped
        self.lowValueChanged.emit(self._low)
        self.valueChanged.emit(self._low, self._high)
        self.update()

    def setHighValue(self, value: int):
        """Set the upper handle value, clamped so it does not cross the lower handle."""
        effective_span = min(self._minimumSpan, max(0, self._maximum - self._minimum))
        lower_bound = min(self._maximum, self._low + effective_span)
        clamped = max(lower_bound, min(int(value), self._maximum))
        if clamped == self._high:
            return
        self._high = clamped
        self.highValueChanged.emit(self._high)
        self.valueChanged.emit(self._low, self._high)
        self.update()

    def setValues(self, low: int, high: int):
        """Set both handle values simultaneously while enforcing bounds and non-crossing."""
        low = int(low)
        high = int(high)
        if low > high:
            low, high = high, low

        low = max(self._minimum, min(low, self._maximum))
        high = max(self._minimum, min(high, self._maximum))

        effective_span = min(self._minimumSpan, max(0, self._maximum - self._minimum))
        if high - low < effective_span:
            high = min(self._maximum, low + effective_span)
            low = max(self._minimum, high - effective_span)

        low_changed = low != self._low
        high_changed = high != self._high
        self._low = low
        self._high = high

        if low_changed:
            self.lowValueChanged.emit(self._low)
        if high_changed:
            self.highValueChanged.emit(self._high)
        if low_changed or high_changed:
            self.valueChanged.emit(self._low, self._high)
            self.update()

    def setThemeColor(self, light: Union[str, QColor, Qt.GlobalColor], dark: Union[str, QColor, Qt.GlobalColor]):
        """Set custom active groove and handle dot colors for light/dark themes."""
        self._lightColor = QColor(light)
        self._darkColor = QColor(dark)
        self.update()

    def sizeHint(self) -> QSize:
        if self._orientation == Qt.Orientation.Horizontal:
            return QSize(220, self._handleDiameter + 4)
        return QSize(self._handleDiameter + 4, 220)

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------
    def _grooveRect(self) -> QRectF:
        pad = self._handleDiameter / 2.0 + 2.0
        if self._orientation == Qt.Orientation.Horizontal:
            cy = self.height() / 2.0
            return QRectF(pad, cy - 2.0, max(1.0, self.width() - pad * 2.0), 4.0)
        cx = self.width() / 2.0
        return QRectF(cx - 2.0, pad, 4.0, max(1.0, self.height() - pad * 2.0))

    def _valueToPos(self, value: int) -> float:
        gr = self._grooveRect()
        span = self._maximum - self._minimum
        ratio = 0.0 if span == 0 else (value - self._minimum) / span
        if self._orientation == Qt.Orientation.Horizontal:
            return gr.left() + ratio * gr.width()
        # Bottom = minimum, Top = maximum for vertical sliders
        return gr.bottom() - ratio * gr.height()

    def _posToValue(self, pos: QPointF) -> int:
        gr = self._grooveRect()
        span = self._maximum - self._minimum
        if span == 0:
            return self._minimum
        if self._orientation == Qt.Orientation.Horizontal:
            ratio = (pos.x() - gr.left()) / max(gr.width(), 1.0)
        else:
            ratio = (gr.bottom() - pos.y()) / max(gr.height(), 1.0)
        ratio = max(0.0, min(1.0, ratio))
        return int(round(self._minimum + ratio * span))

    def _handleCenter(self, index: int) -> QPointF:
        value = self._low if index == 0 else self._high
        coord = self._valueToPos(value)
        if self._orientation == Qt.Orientation.Horizontal:
            return QPointF(coord, self.height() / 2.0)
        return QPointF(self.width() / 2.0, coord)

    def _nearestHandle(self, pos: QPointF) -> int:
        c0 = self._handleCenter(0)
        c1 = self._handleCenter(1)
        d0 = (pos.x() - c0.x()) ** 2 + (pos.y() - c0.y()) ** 2
        d1 = (pos.x() - c1.x()) ** 2 + (pos.y() - c1.y()) ** 2
        if abs(d0 - d1) < 1.0:
            # When overlapping, choose the direction the user clicked relative to the pair
            val = self._posToValue(pos)
            return 1 if val > self._high else 0
        return 0 if d0 < d1 else 1

    # ------------------------------------------------------------------
    # Mouse & keyboard events
    # ------------------------------------------------------------------
    def _updateHandleValue(self, handle: int, value: int):
        if handle == 0:
            self.setLowValue(value)
        else:
            self.setHighValue(value)

    def mousePressEvent(self, event: QMouseEvent):
        if not self.isEnabled() or event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        pos = event.position()
        self._draggingHandle = self._nearestHandle(pos)
        self._activeHandle = self._draggingHandle
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._updateHandleValue(self._draggingHandle, self._posToValue(pos))
        self.sliderPressed.emit()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if not self.isEnabled():
            return
        pos = event.position()
        if self._draggingHandle is not None:
            self._updateHandleValue(self._draggingHandle, self._posToValue(pos))
            event.accept()
            return

        r = self._handleDiameter / 2.0 + 2.0
        hovered = None
        for idx in (0, 1):
            c = self._handleCenter(idx)
            if (pos.x() - c.x()) ** 2 + (pos.y() - c.y()) ** 2 <= r * r:
                hovered = idx
                break
        if hovered != self._hoverHandle:
            self._hoverHandle = hovered
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._draggingHandle is not None and event.button() == Qt.MouseButton.LeftButton:
            self._draggingHandle = None
            self.sliderReleased.emit()
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if self._hoverHandle is not None:
            self._hoverHandle = None
            self.update()
        super().leaveEvent(event)

    def focusNextPrevChild(self, next_child: bool) -> bool:
        if self.hasFocus():
            if next_child and self._activeHandle == 0:
                self._activeHandle = 1
                self.update()
                return False
            if not next_child and self._activeHandle == 1:
                self._activeHandle = 0
                self.update()
                return False
        return super().focusNextPrevChild(next_child)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return

        key = event.key()
        delta = 0
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            delta = -self._singleStep
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            delta = self._singleStep
        elif key == Qt.Key.Key_PageDown:
            delta = -self._pageStep
        elif key == Qt.Key.Key_PageUp:
            delta = self._pageStep
        elif key == Qt.Key.Key_Home:
            if self._activeHandle == 0:
                self.setLowValue(self._minimum)
            else:
                self.setHighValue(self._low + min(self._minimumSpan, self._maximum - self._minimum))
            event.accept()
            return
        elif key == Qt.Key.Key_End:
            if self._activeHandle == 0:
                self.setLowValue(self._high - min(self._minimumSpan, self._maximum - self._minimum))
            else:
                self.setHighValue(self._maximum)
            event.accept()
            return
        else:
            super().keyPressEvent(event)
            return

        cur = self._low if self._activeHandle == 0 else self._high
        self._updateHandleValue(self._activeHandle, cur + delta)
        event.accept()

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def _activeColor(self) -> QColor:
        if not self.isEnabled():
            return QColor(255, 255, 255, 65) if isDarkTheme() else QColor(0, 0, 0, 65)
        if self._lightColor.isValid() or self._darkColor.isValid():
            return autoFallbackThemeColor(self._lightColor, self._darkColor)
        return surface_spec(self, SurfaceRole.INPUT, SurfaceState.SELECTED).accent

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing)

        spec = surface_spec(
            self,
            SurfaceRole.INPUT,
            SurfaceState.DISABLED if not self.isEnabled() else SurfaceState.NORMAL,
        )
        gr = self._grooveRect()

        # Inactive groove
        painter.setPen(Qt.PenStyle.NoPen)
        if spec.highContrast:
            painter.setBrush(spec.border)
        else:
            painter.setBrush(QColor(255, 255, 255, 115) if spec.dark else QColor(0, 0, 0, 96))
        painter.drawRoundedRect(gr, 2.0, 2.0)

        # Active range groove
        p_low = self._valueToPos(self._low)
        p_high = self._valueToPos(self._high)
        if self._orientation == Qt.Orientation.Horizontal:
            active_rect = QRectF(p_low, gr.top(), max(0.0, p_high - p_low), gr.height())
        else:
            top = min(p_low, p_high)
            active_rect = QRectF(gr.left(), top, gr.width(), abs(p_low - p_high))
        painter.setBrush(self._activeColor())
        painter.drawRoundedRect(active_rect, 2.0, 2.0)

        # Draw handles (draw active handle last so it stays on top when overlapping)
        order = (1, 0) if self._activeHandle == 0 else (0, 1)
        outer_r = self._handleDiameter / 2.0 - 1.0
        for idx in order:
            c = self._handleCenter(idx)
            if spec.highContrast:
                painter.setPen(QPen(spec.border, spec.borderWidth))
                painter.setBrush(spec.background)
            else:
                painter.setPen(QPen(QColor(0, 0, 0, 90 if spec.dark else 28), 1.0))
                painter.setBrush(QColor(69, 69, 69) if spec.dark else Qt.GlobalColor.white)
            painter.drawEllipse(c, outer_r, outer_r)

            if self._draggingHandle == idx:
                inner_r = 4.0
            elif self._hoverHandle == idx:
                inner_r = 6.2
            else:
                inner_r = 5.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._activeColor())
            painter.drawEllipse(c, inner_r, inner_r)

            if self.hasFocus() and self.isEnabled() and idx == self._activeHandle:
                ring_rect = QRectF(c.x() - outer_r - 2.0, c.y() - outer_r - 2.0, (outer_r + 2.0) * 2.0, (outer_r + 2.0) * 2.0)
                paint_focus_ring(painter, self, outer_r + 2.0, ring_rect)

    lowValue_ = Property(int, lowValue, setLowValue)
    highValue_ = Property(int, highValue, setHighValue)
    minimum_ = Property(int, minimum, setMinimum)
    maximum_ = Property(int, maximum, setMaximum)
    minimumSpan_ = Property(int, minimumSpan, setMinimumSpan)
