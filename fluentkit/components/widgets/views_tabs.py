# coding:utf-8
"""Rounded tab bar and tab widget controls with synchronized switching and closing."""
from typing import Optional, Union
from uuid import uuid4

from PySide6.QtCore import Property, QEvent, QLocale, QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QKeyEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from ...common.color import autoFallbackThemeColor
from ...common.design_tokens import designMetric
from ...common.font import getFont
from ...common.icon import FluentIcon, FluentIconBase, drawIcon
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    has_user_custom_qss,
    is_high_contrast,
    paint_focus_ring,
    subscribe_material_surface,
)
from ...common.router import qrouter
from .acrylic_label import _is_qt_valid
from .menu import RoundMenu
from .tab_view import TabBar, TabCloseButtonDisplayMode, TabItem, TabToolButton, TabWidget, checkIndex


def _is_zh_locale(widget: Optional[QWidget] = None) -> bool:
    cur = widget
    while cur is not None and _is_qt_valid(cur):
        try:
            if cur.testAttribute(Qt.WidgetAttribute.WA_SetLocale):
                return cur.locale().name().lower().startswith("zh")
            if cur.isWindow():
                break
            cur = cur.parentWidget()
        except Exception:
            break
    try:
        return QLocale().name().lower().startswith("zh")
    except Exception:
        return False


def _set_auto_accessible_name(widget: Optional[QWidget], name: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleName")
    current = widget.accessibleName()
    if current and current != last_auto:
        return
    if current != name:
        widget.setAccessibleName(name)
    widget.setProperty("_m20AutoAccessibleName", name)


def _set_auto_accessible_description(widget: Optional[QWidget], desc: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleDesc")
    current = widget.accessibleDescription()
    if current and current != last_auto:
        return
    if current != desc:
        widget.setAccessibleDescription(desc)
    widget.setProperty("_m20AutoAccessibleDesc", desc)


def _set_auto_tooltip(widget: Optional[QWidget], tip: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoToolTip")
    current = widget.toolTip()
    if current and current != last_auto:
        return
    if current != tip:
        widget.setToolTip(tip)
    widget.setProperty("_m20AutoToolTip", tip)


def _apply_auto_fixed_height(widget: QWidget, height: int) -> None:
    if not _is_qt_valid(widget):
        return
    h = int(height)
    last_auto = widget.property("_m20AutoHeight")
    if last_auto is not None and (widget.minimumHeight() != last_auto or widget.maximumHeight() != last_auto):
        return
    if widget.minimumHeight() != h or widget.maximumHeight() != h:
        widget.setFixedHeight(h)
    widget.setProperty("_m20AutoHeight", h)


def _apply_auto_fixed_size(widget: QWidget, size: int) -> None:
    if not _is_qt_valid(widget):
        return
    s = int(size)
    last_auto = widget.property("_m20AutoSize")
    if last_auto is not None and (
        widget.minimumWidth() != last_auto
        or widget.maximumWidth() != last_auto
        or widget.minimumHeight() != last_auto
        or widget.maximumHeight() != last_auto
    ):
        return
    if widget.width() != s or widget.height() != s or widget.minimumWidth() != s or widget.maximumWidth() != s:
        widget.setFixedSize(s, s)
    widget.setProperty("_m20AutoSize", s)


def _round_tab_metrics(widget: Optional[QWidget], font_metrics=None):
    ctrl_h = int(designMetric("controlHeight", widget=widget, default=32))
    bar_h = int(designMetric("tabBarHeight", widget=widget, default=max(36, ctrl_h + 16)))
    item_h = int(designMetric("tabItemHeight", widget=widget, default=max(28, ctrl_h + 4)))
    if item_h > bar_h - 4:
        item_h = max(24, bar_h - 4)
    font_px = int(
        designMetric(
            "tabFontSize",
            widget=widget,
            default=designMetric("inputFontSize", widget=widget, default=13),
        )
    )
    if font_metrics is not None:
        needed_item_h = int(font_metrics.height()) + 16
        if needed_item_h > item_h:
            item_h = needed_item_h
            bar_h = max(bar_h, item_h + 8)
    close_sz = max(18, min(28, item_h - 14))
    add_sz = max(24, min(38, bar_h - 18))
    return bar_h, item_h, font_px, close_sz, add_sz


class _RoundTabToolButton(TabToolButton):
    """Tab tool button with clean high-contrast idle appearance and keyboard activation."""

    _hcBorderOnlyOnInteract = False

    def setHcBorderOnlyOnInteract(self, enabled: bool):
        self._hcBorderOnlyOnInteract = bool(enabled)
        self.update()

    def keyPressEvent(self, e: QKeyEvent):
        if self.isEnabled() and e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            e.accept()
            return
        super().keyPressEvent(e)

    def _drawIcon(self, icon, painter: QPainter, rect: QRectF, state=QIcon.Off):
        spec = control_state_spec(
            self,
            SurfaceRole.NAV,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            disabled=not self.isEnabled(),
        )
        color = spec.foreground if spec.highContrast else ("#eaeaea" if spec.dark else "#484848")
        if hasattr(icon, "icon"):
            icon = icon.icon(color=color)
        drawIcon(icon, painter, rect, state)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)

        enabled = self.isEnabled()
        hc = is_high_contrast(self) and not has_user_custom_qss(self)
        has_focus = self.hasFocus()
        interacting = self.isHover or self.isPressed or has_focus

        spec = control_state_spec(
            self,
            SurfaceRole.INPUT if hc else SurfaceRole.NAV,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=has_focus,
            selected=self.isChecked(),
            disabled=not enabled,
        )

        if self.isHover or self.isPressed:
            painter.setBrush(spec.background)
        else:
            painter.setBrush(Qt.NoBrush)

        draw_hc_border = hc and (interacting or not self._hcBorderOnlyOnInteract)
        if draw_hc_border:
            pen_color = spec.focusRing if (has_focus and enabled) else spec.border
            painter.setPen(QPen(pen_color, spec.borderWidth))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0), 5.0, 5.0)
        elif self.isHover or self.isPressed:
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0), 5.0, 5.0)

        if self._icon is not None:
            painter.save()
            if not enabled and not hc:
                painter.setOpacity(0.43)
            elif self.isPressed and not hc:
                painter.setOpacity(0.63)

            w, h = self.iconSize().width(), self.iconSize().height()
            y = (self.height() - h) / 2.0
            x = (self.width() - w) / 2.0
            self._drawIcon(self._icon, painter, QRectF(x, y, w, h))
            painter.restore()

        if has_focus and enabled:
            paint_focus_ring(painter, self, 5.0)


class _RoundTabItem(TabItem):
    """Pill-styled rounded tab item with theme, disabled, elided-text, and focus-ring states."""

    def _postInit(self):
        self._settingAutoFont = False
        self._hasExplicitFont = False
        super()._postInit()
        # Replace base TabToolButton with HC-clean close button (icon-only when idle)
        old_close = self.closeButton
        old_close.hide()
        old_close.deleteLater()
        self.closeButton = _RoundTabToolButton(FluentIcon.CLOSE, self)
        self.closeButton.setHcBorderOnlyOnInteract(True)
        self.closeButton.clicked.connect(self.closed)
        # Reset after TabItem.__initWidget() calls setFont(self, 12) internally
        self._hasExplicitFont = False
        self.borderRadius = 16
        self._isPillRadiusAuto = True
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.closeButton.setIconSize(QSize(10, 10))
        self.closeButton.setFocusPolicy(Qt.TabFocus)
        self.shadowEffect.setEnabled(False)
        self._applyDensityMetrics()
        self._refreshCloseButtonA11y()
        subscribe_material_surface(self, self._onMaterialOrTokenChanged)

    def _onMaterialOrTokenChanged(self):
        self._applyDensityMetrics()
        self.update()

    def _setAutoFont(self, font: QFont):
        self._settingAutoFont = True
        try:
            self.setFont(font)
        finally:
            self._settingAutoFont = False

    def _closeRightMargin(self) -> int:
        return 4 if (self.width() < 96 and not self._hasIcon()) else 8

    def _applyDensityMetrics(self):
        _bar_h, _item_h, font_px, _close_sz, _add_sz = _round_tab_metrics(self)
        if not self._hasExplicitFont:
            bar = self._findTabBar()
            if bar is not None and getattr(bar, "_hasExplicitFont", False):
                self._setAutoFont(bar.font())
            else:
                self._setAutoFont(getFont(font_px))
        _bar_h, item_h, _font_px, close_sz, _add_sz = _round_tab_metrics(self, self.fontMetrics())
        _apply_auto_fixed_height(self, item_h)
        _apply_auto_fixed_size(self.closeButton, close_sz)
        self.closeButton.move(
            self.width() - self._closeRightMargin() - self.closeButton.width(),
            int((self.height() - self.closeButton.height()) / 2),
        )

    def _hasIcon(self) -> bool:
        return not self._icon.isNull() if isinstance(self._icon, QIcon) else bool(self._icon)

    def _textInsets(self, *, forPreferred: bool = False):
        has_icon = self._hasIcon()
        compact = (not forPreferred) and (not has_icon) and self.width() < 96
        left = 34 if has_icon else (10 if compact else 14)
        close_vis = self.closeButtonDisplayMode == TabCloseButtonDisplayMode.ALWAYS or (
            self.closeButtonDisplayMode == TabCloseButtonDisplayMode.ON_HOVER
            and (self.isSelected or self.isHover)
        )
        if close_vis:
            margin = 4 if compact else 8
            right = self.closeButton.width() + margin + 4
        else:
            right = 10 if compact else 14
        return left, right

    def preferredTabWidth(self) -> int:
        """Compute ideal readable width for the tab title, clamped to bar min/max bounds."""
        left, right = self._textInsets(forPreferred=True)
        text_w = self.fontMetrics().horizontalAdvance(self.text())
        raw = left + text_w + right + 8
        bar = self._findTabBar()
        min_w = bar.tabMinimumWidth() if bar is not None else 72
        max_w = bar.tabMaximumWidth() if bar is not None else 220
        return max(min_w, min(max_w, int(raw)))

    def displayedText(self) -> str:
        """Return the text actually rendered in the current tab width (elided with ellipsis if needed)."""
        left, right = self._textInsets()
        max_w = int(max(0, self.width() - left - right))
        text = self.text()
        if max_w <= 0:
            return ""
        if self.fontMetrics().horizontalAdvance(text) > max_w:
            return self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max_w)
        return text

    def _refreshCloseButtonA11y(self):
        text = self.text().strip()
        if _is_zh_locale(self):
            label = f"关闭 {text}" if text else "关闭标签页"
        else:
            label = f"Close {text}" if text else "Close tab"
        _set_auto_accessible_name(self.closeButton, label)
        _set_auto_tooltip(self.closeButton, label)

    def setText(self, text: str):
        super().setText(text)
        _set_auto_accessible_name(self, text)
        _set_auto_tooltip(self, text)
        if hasattr(self, "closeButton"):
            self._refreshCloseButtonA11y()
        bar = self._findTabBar()
        if bar is not None and not getattr(bar, "_inRelayout", False):
            bar._relayoutTabs()

    def setFont(self, font: QFont):
        is_auto = getattr(self, "_settingAutoFont", False)
        if not is_auto:
            self._hasExplicitFont = True
        super().setFont(font)
        if not is_auto and hasattr(self, "closeButton"):
            self._applyDensityMetrics()
            bar = self._findTabBar()
            if bar is not None and not getattr(bar, "_inRelayout", False):
                bar._applyDensityMetrics()
                bar._relayoutTabs()

    def sizeHint(self):
        return QSize(self.preferredTabWidth(), self.height())

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshCloseButtonA11y()
        elif e.type() == QEvent.Type.FontChange and not getattr(self, "_settingAutoFont", False):
            if hasattr(self, "closeButton"):
                self._applyDensityMetrics()
        super().changeEvent(e)

    def _effectiveRadius(self) -> float:
        if self._isPillRadiusAuto:
            return max(10.0, (self.height() - 4) / 2.0)
        return float(max(0, self.borderRadius))

    def setBorderRadius(self, radius: int):
        """Set explicit corner radius in logical pixels."""
        self._isPillRadiusAuto = False
        self.borderRadius = max(0, int(radius))
        self.update()

    def setShadowEnabled(self, isEnabled: bool):
        """Toggle subtle elevation shadow for selected rounded tab."""
        self.isShadowEnabled = bool(isEnabled)
        if hasattr(self, "shadowEffect"):
            self.shadowEffect.setEnabled(False)
        self.update()

    def setSelected(self, isSelected: bool):
        """Update selected state and keep close button visibility synchronized."""
        self.isSelected = bool(isSelected)
        if self.closeButtonDisplayMode == TabCloseButtonDisplayMode.ON_HOVER:
            self.closeButton.setVisible(self.isSelected or self.isHover)
        if self.isSelected:
            self.raise_()
        self.update()

    def resizeEvent(self, e):
        btn = self.closeButton
        btn.move(
            self.width() - self._closeRightMargin() - btn.width(),
            int((self.height() - btn.height()) / 2),
        )

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        bar = self._findTabBar()
        key = e.key()
        if bar is not None and key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End):
            bar._handleKeyboardMove(self, key)
            e.accept()
            return
        if bar is not None and key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            bar._activateItem(self)
            e.accept()
            return
        if bar is not None and key == Qt.Key_W and (e.modifiers() & Qt.ControlModifier):
            if bar.tabsClosable():
                idx = bar.items.index(self) if self in bar.items else -1
                if idx >= 0:
                    bar.tabCloseRequested.emit(idx)
                    e.accept()
                    return
        super().keyPressEvent(e)

    def _findTabBar(self) -> Optional["RoundTabBar"]:
        p = self.parentWidget()
        while p is not None:
            if isinstance(p, RoundTabBar):
                return p
            p = p.parentWidget()
        return None

    def _effectiveTextColor(self) -> QColor:
        if self.isEnabled() and self.textColor is not None and self.textColor.isValid():
            return self.textColor
        role = SurfaceRole.CARD if self.isSelected else SurfaceRole.NAV
        spec = control_state_spec(
            self,
            role,
            hovered=self.isHover,
            pressed=self.isPressed,
            selected=self.isSelected,
            focused=self.hasFocus(),
            disabled=not self.isEnabled(),
        )
        if not self.isEnabled():
            return spec.foreground
        return spec.foreground if self.isSelected else spec.secondaryForeground

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        r = self._effectiveRadius()
        rect = QRectF(self.rect()).adjusted(1.5, 2.0, -1.5, -2.0)

        enabled = self.isEnabled()
        if self.isSelected:
            spec = control_state_spec(
                self,
                SurfaceRole.CARD,
                hovered=self.isHover,
                pressed=self.isPressed,
                selected=True,
                focused=self.hasFocus(),
                disabled=not enabled,
            )
            if self._hasCustomSelectedBg:
                bg = self.darkSelectedBackgroundColor if spec.dark else self.lightSelectedBackgroundColor
            else:
                bg = spec.background
            accent = autoFallbackThemeColor(QColor(), QColor()) if not spec.accent.isValid() else spec.accent
            if not enabled:
                border_color = spec.border
            elif spec.highContrast and self.hasFocus():
                border_color = spec.focusRing
            elif spec.highContrast:
                border_color = spec.border
            elif self.hasFocus():
                border_color = spec.focusRing
            else:
                border_color = spec.border
            painter.setBrush(bg)
            painter.setPen(QPen(border_color, spec.borderWidth if spec.highContrast else 1.0))
            painter.drawRoundedRect(rect, r, r)

            # bottom pill accent bar for active tab clarity (including High Contrast)
            if enabled:
                bar_w = max(16.0, min(28.0, rect.width() * 0.34))
                bar_rect = QRectF(
                    rect.center().x() - bar_w / 2.0,
                    rect.bottom() - 3.0,
                    bar_w,
                    2.2,
                )
                painter.setPen(Qt.NoPen)
                painter.setBrush(accent)
                painter.drawRoundedRect(bar_rect, 1.1, 1.1)
        elif enabled and (self.isPressed or self.isHover or self.hasFocus()):
            spec = control_state_spec(
                self,
                SurfaceRole.NAV,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=False,
            )
            painter.setBrush(spec.background if (self.isPressed or self.isHover) else Qt.NoBrush)
            if spec.highContrast:
                pen_color = spec.focusRing if self.hasFocus() else spec.border
                painter.setPen(QPen(pen_color, spec.borderWidth))
                painter.drawRoundedRect(rect, r, r)
            elif self.isPressed or self.isHover:
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(rect, r, r)
        else:
            spec = control_state_spec(self, SurfaceRole.NAV, disabled=not enabled)
            if not enabled and not spec.highContrast:
                painter.setOpacity(0.5)
            painter.setBrush(Qt.NoBrush)

        # draw icon
        has_icon = self._hasIcon()
        if has_icon:
            if not enabled and not spec.highContrast:
                painter.setOpacity(0.45)
            elif not self.isSelected and enabled and not spec.highContrast:
                painter.setOpacity(0.75 if spec.dark else 0.68)
            drawIcon(self._icon, painter, QRectF(12, (self.height() - 16) / 2.0, 16, 16))
            painter.setOpacity(1.0)

        # draw text
        self._drawRoundText(painter, has_icon)

        # draw keyboard focus ring
        if self.hasFocus() and enabled:
            painter.setOpacity(1.0)
            paint_focus_ring(painter, self, r)

    def _drawRoundText(self, painter: QPainter, has_icon: bool):
        left, right_pad = self._textInsets()
        text_rect = QRectF(left, 0, max(0.0, self.width() - left - right_pad), self.height())
        if text_rect.width() <= 0:
            return
        color = self._effectiveTextColor()
        painter.setFont(self.font())
        painter.setPen(QPen(color))
        display_text = self.displayedText()
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, display_text)


class RoundTabBar(TabBar):
    """Pill-shaped rounded tab bar with synchronized selection, closing, and keyboard navigation."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._tabSpacing = 6
        self._tabRadius = 16
        self._autoCloseOnRequest = False
        self._isTabShadowEnabled = False
        self._settingAutoFont = False
        self._hasExplicitFont = False
        self._inRelayout = False
        self._overflowMenu: Optional[RoundMenu] = None

        self.overflowButton = _RoundTabToolButton(FluentIcon.MORE, self)
        self.overflowButton.setHcBorderOnlyOnInteract(False)
        self.overflowButton.setIconSize(QSize(14, 14))
        self.overflowButton.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.overflowButton.clicked.connect(self._showOverflowMenu)
        self.overflowButton.hide()

        self.itemLayout.setSpacing(self._tabSpacing)
        self.hBoxLayout.setContentsMargins(0, 0, 4, 0)
        self.setTabMinimumWidth(72)
        self.setTabMaximumWidth(220)
        self.addButton.setIconSize(QSize(12, 12))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._applyDensityMetrics()
        self._refreshAccessibleTexts()
        self._relayoutTabs()
        subscribe_material_surface(self, self._onMaterialOrTokenChanged)

    def _onMaterialOrTokenChanged(self):
        self._applyDensityMetrics()
        self._relayoutTabs()
        self.update()

    def _setAutoFont(self, font: QFont):
        self._settingAutoFont = True
        try:
            self.setFont(font)
        finally:
            self._settingAutoFont = False

    def _positionOverflowButton(self):
        btn = getattr(self, "overflowButton", None)
        if btn is None or not _is_qt_valid(btn):
            return
        x = max(0, self.width() - 4 - btn.width())
        y = max(0, int((self.height() - btn.height()) / 2))
        btn.move(x, y)
        btn.raise_()

    def _applyDensityMetrics(self):
        _bar_h, _item_h, font_px, _close_sz, _add_sz = _round_tab_metrics(self)
        if not getattr(self, "_hasExplicitFont", False):
            self._setAutoFont(getFont(font_px))
        max_item_h = 0
        for item in self.items:
            if isinstance(item, _RoundTabItem):
                item._applyDensityMetrics()
                if item.height() > max_item_h:
                    max_item_h = item.height()
        bar_h, item_h, _font_px, _close_sz, add_sz = _round_tab_metrics(self, self.fontMetrics())
        if max_item_h > 0:
            bar_h = max(bar_h, max_item_h + 8)
            item_h = max(item_h, max_item_h)
        _apply_auto_fixed_height(self, bar_h)
        v_pad = max(2, (bar_h - item_h) // 2)
        self.itemLayout.setContentsMargins(6, v_pad, 6, v_pad)
        _apply_auto_fixed_size(self.addButton, add_sz)
        if hasattr(self, "overflowButton"):
            _apply_auto_fixed_size(self.overflowButton, add_sz)
            self._positionOverflowButton()
        self.itemLayout.invalidate()
        self.hBoxLayout.invalidate()

    def _refreshAccessibleTexts(self):
        if _is_zh_locale(self):
            _set_auto_accessible_name(self, "圆角标签栏")
            _set_auto_accessible_description(
                self, "使用左右方向键、Home/End 切换标签页，Enter/Space 激活，Ctrl+W 关闭当前标签页"
            )
            add_label = "新建标签页"
            overflow_label = "更多标签页"
        else:
            _set_auto_accessible_name(self, "Round tab bar")
            _set_auto_accessible_description(
                self, "Use Left/Right, Home/End to navigate tabs, Enter/Space to activate, Ctrl+W to close"
            )
            add_label = "Add tab"
            overflow_label = "More tabs"
        _set_auto_accessible_name(self.addButton, add_label)
        _set_auto_tooltip(self.addButton, add_label)
        if hasattr(self, "overflowButton"):
            _set_auto_accessible_name(self.overflowButton, overflow_label)
            _set_auto_tooltip(self.overflowButton, overflow_label)
        for item in self.items:
            if isinstance(item, _RoundTabItem):
                item._refreshCloseButtonA11y()

    def _showOverflowMenu(self):
        if self._overflowMenu is not None and _is_qt_valid(self._overflowMenu):
            self._overflowMenu.close()
            self._overflowMenu.deleteLater()
            self._overflowMenu = None

        visible_items = [(i, it) for i, it in enumerate(self.items) if not it.isHidden()]
        if not visible_items:
            return

        menu = RoundMenu(parent=self)
        for idx, item in visible_items:
            is_active = idx == self._currentIndex
            icon = FluentIcon.ACCEPT.icon() if is_active else QIcon()
            act = QAction(icon, item.text(), menu)
            act.setCheckable(True)
            act.setChecked(is_active)
            act.setEnabled(item.isEnabled())
            act.triggered.connect(lambda _checked=False, _i=idx: self._selectFromOverflow(_i))
            menu.addAction(act)

        self._overflowMenu = menu
        menu.view.adjustSize()
        menu.adjustSize()
        btn_right = self.overflowButton.mapToGlobal(QPoint(self.overflowButton.width(), 0)).x()
        btn_bottom = self.overflowButton.mapToGlobal(QPoint(0, self.overflowButton.height())).y()
        pos = QPoint(max(0, btn_right - menu.width()), btn_bottom + 2)
        menu.exec(pos, ani=False)

    def _selectFromOverflow(self, index: int):
        if 0 <= index < len(self.items):
            item = self.items[index]
            if item.isEnabled() and not item.isHidden():
                self._activateItem(item)
                item.setFocus(Qt.OtherFocusReason)
                self.ensureWidgetVisible(item, 6, 0)

    def _relayoutTabs(self):
        if getattr(self, "_inRelayout", False) or not hasattr(self, "overflowButton"):
            return
        self._inRelayout = True
        try:
            visible_items = [it for it in self.items if not it.isHidden()]
            if not visible_items:
                self.overflowButton.hide()
                self.setViewportMargins(0, 0, 0, 0)
                if self.view.minimumWidth() != 0:
                    self.view.setMinimumWidth(0)
                return

            bar_w = self.width()
            min_w = self.tabMinimumWidth()
            max_w = self.tabMaximumWidth()
            spacing = self._tabSpacing
            n = len(visible_items)
            total_gaps = max(0, (n - 1) * spacing)
            m_item = self.itemLayout.contentsMargins()
            m_hbox = self.hBoxLayout.contentsMargins()
            base_chrome = m_item.left() + m_item.right() + m_hbox.left() + m_hbox.right()
            add_w = (self.addButton.width() + 3) if not self.addButton.isHidden() else 0

            preferred = [
                it.preferredTabWidth() if isinstance(it, _RoundTabItem) else max(min_w, min(max_w, it.sizeHint().width()))
                for it in visible_items
            ]
            total_pref = sum(preferred) + total_gaps

            active_item = self.items[self._currentIndex] if 0 <= self._currentIndex < len(self.items) else None
            active_pos = visible_items.index(active_item) if active_item in visible_items else -1

            avail_no_ov = max(0, bar_w - base_chrome - add_w)
            is_overflow = bar_w > 0 and total_pref > avail_no_ov

            if not is_overflow:
                self.overflowButton.hide()
                self.setViewportMargins(0, 0, 0, 0)
                widths = list(preferred)
            else:
                self.overflowButton.show()
                self._positionOverflowButton()
                ov_reserve = self.overflowButton.width() + 8
                self.setViewportMargins(0, 0, ov_reserve, 0)
                vp_w = max(0, bar_w - ov_reserve)
                avail_with_ov = max(0, vp_w - base_chrome)

                if self.isScrollable():
                    widths = list(preferred)
                else:
                    widths = [min(p, min_w) for p in preferred]
                    if active_pos >= 0:
                        active_pref = preferred[active_pos]
                        active_cap = max(min(min_w, avail_with_ov), min(max_w, avail_with_ov))
                        active_w = min(active_pref, active_cap)
                        widths[active_pos] = active_w
                        remaining = avail_with_ov - total_gaps - active_w
                        inactive_indices = [i for i in range(n) if i != active_pos]
                        extra = remaining - sum(widths[i] for i in inactive_indices)
                        if extra > 0 and inactive_indices:
                            # Distribute spare viewport width fairly to inactive tabs up to preferred width
                            growable = [i for i in inactive_indices if widths[i] < preferred[i]]
                            while extra > 0 and growable:
                                share = max(1, extra // len(growable))
                                next_growable = []
                                progressed = False
                                for i in growable:
                                    if extra <= 0:
                                        break
                                    need = preferred[i] - widths[i]
                                    add = min(need, share, extra)
                                    if add > 0:
                                        widths[i] += add
                                        extra -= add
                                        progressed = True
                                    if widths[i] < preferred[i]:
                                        next_growable.append(i)
                                if not progressed:
                                    break
                                growable = next_growable
                    else:
                        extra = (avail_with_ov - total_gaps) - sum(widths)
                        if extra > 0:
                            growable = [i for i in range(n) if widths[i] < preferred[i]]
                            while extra > 0 and growable:
                                share = max(1, extra // len(growable))
                                next_growable = []
                                progressed = False
                                for i in growable:
                                    if extra <= 0:
                                        break
                                    need = preferred[i] - widths[i]
                                    add = min(need, share, extra)
                                    if add > 0:
                                        widths[i] += add
                                        extra -= add
                                        progressed = True
                                    if widths[i] < preferred[i]:
                                        next_growable.append(i)
                                if not progressed:
                                    break
                                growable = next_growable

            for item, w in zip(visible_items, widths):
                w = max(1, int(w))
                if item.minimumWidth() != w or item.maximumWidth() != w:
                    item.setMinimumWidth(w)
                    item.setMaximumWidth(w)

            content_w = sum(max(1, int(w)) for w in widths) + total_gaps + base_chrome + add_w
            vp_w_cur = self.viewport().width() if self.viewport() is not None else bar_w
            target_view_w = max(vp_w_cur, content_w) if is_overflow else 0
            if self.view.minimumWidth() != target_view_w:
                self.view.setMinimumWidth(target_view_w)
            if is_overflow and self.view.width() < content_w:
                self.view.resize(content_w, max(self.view.height(), self.height()))

            self.itemLayout.invalidate()
            self.hBoxLayout.invalidate()
            self.itemLayout.activate()
            self.hBoxLayout.activate()

            if active_item is not None and not active_item.isHidden() and is_overflow:
                self.ensureWidgetVisible(active_item, 6, 0)
        finally:
            self._inRelayout = False

    def minimumSizeHint(self) -> QSize:
        return QSize(min(120, max(self.minimumWidth(), 80)), self.height())

    def setFont(self, font: QFont):
        is_auto = getattr(self, "_settingAutoFont", False)
        if not is_auto:
            self._hasExplicitFont = True
        super().setFont(font)
        if not is_auto and hasattr(self, "items") and not getattr(self, "_inRelayout", False):
            self._applyDensityMetrics()
            self._relayoutTabs()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._positionOverflowButton()
        self._relayoutTabs()

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshAccessibleTexts()
        elif e.type() == QEvent.Type.FontChange and not getattr(self, "_settingAutoFont", False):
            if hasattr(self, "items") and not getattr(self, "_inRelayout", False):
                self._applyDensityMetrics()
                self._relayoutTabs()
        super().changeEvent(e)

    def setAddButtonVisible(self, isVisible: bool):
        super().setAddButtonVisible(isVisible)
        self._relayoutTabs()

    def setCloseButtonDisplayMode(self, mode: TabCloseButtonDisplayMode):
        super().setCloseButtonDisplayMode(mode)
        self._relayoutTabs()

    def setScrollable(self, scrollable: bool):
        super().setScrollable(scrollable)
        self._relayoutTabs()

    def setTabMinimumWidth(self, width: int):
        super().setTabMinimumWidth(width)
        self._relayoutTabs()

    def setTabMaximumWidth(self, width: int):
        super().setTabMaximumWidth(width)
        self._relayoutTabs()

    def setTabIcon(self, index: int, icon: Union[QIcon, FluentIconBase, str]):
        super().setTabIcon(index, icon)
        self._relayoutTabs()

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        key = e.key()
        enabled_items = [it for it in self.items if it.isEnabled() and not it.isHidden()]
        if enabled_items and key in (
            Qt.Key_Left,
            Qt.Key_Right,
            Qt.Key_Home,
            Qt.Key_End,
            Qt.Key_Return,
            Qt.Key_Enter,
            Qt.Key_Space,
        ):
            cur = self.items[self._currentIndex] if 0 <= self._currentIndex < len(self.items) else None
            if cur is None or cur not in enabled_items:
                cur = enabled_items[0]
            if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End):
                self._handleKeyboardMove(cur, key)
            else:
                cur.setFocus(Qt.OtherFocusReason)
                self._activateItem(cur)
            e.accept()
            return
        if key == Qt.Key_W and (e.modifiers() & Qt.ControlModifier):
            if self.tabsClosable() and 0 <= self._currentIndex < len(self.items):
                self.tabCloseRequested.emit(self._currentIndex)
                e.accept()
                return
        super().keyPressEvent(e)

    def tabBorderRadius(self) -> int:
        """Return corner radius in logical pixels for rounded tab items."""
        return self._tabRadius

    def setTabBorderRadius(self, radius: int):
        """Set explicit corner radius in logical pixels for all tab items."""
        self._tabRadius = max(0, int(radius))
        for item in self.items:
            item.setBorderRadius(self._tabRadius)
        self.update()

    def tabSpacing(self) -> int:
        """Return horizontal gap between tab items."""
        return self._tabSpacing

    def setTabSpacing(self, spacing: int):
        """Set horizontal gap between tab items."""
        self._tabSpacing = max(0, int(spacing))
        self.itemLayout.setSpacing(self._tabSpacing)
        self._relayoutTabs()
        self.update()

    def insertTab(
        self,
        index: int,
        routeKey: str,
        text: str,
        icon: Union[QIcon, str, FluentIconBase] = None,
        onClick=None,
    ):
        """Insert a rounded pill tab at the given position.

        Parameters
        ----------
        index: int
            Insert index, or -1 to append.
        routeKey: str
            Unique route key identifying the tab.
        text: str
            Display text of the tab.
        icon: QIcon | str | FluentIconBase, optional
            Optional leading icon.
        onClick: callable, optional
            Slot connected to item press.
        """
        if routeKey in self.itemMap:
            raise ValueError(f"The route key `{routeKey}` is duplicated.")

        if index < 0 or index > len(self.items):
            index = len(self.items)

        had_items = len(self.items) > 0
        if had_items and index <= self._currentIndex and self._currentIndex >= 0:
            self._currentIndex += 1

        item = _RoundTabItem(text, self.view, icon)
        item.setRouteKey(routeKey)
        _set_auto_accessible_name(item, text)
        _set_auto_tooltip(item, text)
        item._refreshCloseButtonA11y()
        if self._tabRadius != 16:
            item.setBorderRadius(self._tabRadius)

        w = item.preferredTabWidth()
        item.setMinimumWidth(w)
        item.setMaximumWidth(w)
        item.setShadowEnabled(self.isTabShadowEnabled())
        item.setCloseButtonDisplayMode(self.closeButtonDisplayMode)
        if self.lightSelectedBackgroundColor != QColor(249, 249, 249) or self.darkSelectedBackgroundColor != QColor(40, 40, 40):
            item.setSelectedBackgroundColor(
                self.lightSelectedBackgroundColor, self.darkSelectedBackgroundColor
            )

        item.pressed.connect(self._onItemPressed)
        item.doubleClicked.connect(lambda _item=item: self._emitDoubleClick(_item))
        item.closed.connect(lambda _item=item: self._emitCloseRequest(_item))
        if onClick:
            item.pressed.connect(onClick)

        self.itemLayout.insertWidget(index, item, 0)
        self.items.insert(index, item)
        self.itemMap[routeKey] = item

        if not had_items:
            self._currentIndex = -1
            self.setCurrentIndex(0)
            self.currentChanged.emit(0)

        self._applyDensityMetrics()
        self._relayoutTabs()
        self.update()
        return item

    def _emitDoubleClick(self, item: TabItem):
        if item in self.items:
            self.tabBarDoubleClicked.emit(self.items.index(item))

    def _emitCloseRequest(self, item: TabItem):
        if item in self.items:
            self.tabCloseRequested.emit(self.items.index(item))

    def _onItemPressed(self):
        sender = self.sender()
        if sender in self.items:
            self._activateItem(sender)

    def _activateItem(self, item: TabItem):
        if not item.isEnabled() or item not in self.items:
            return
        index = self.items.index(item)
        self.tabBarClicked.emit(index)
        if index != self._currentIndex:
            self.setCurrentIndex(index)
            self.currentChanged.emit(index)

    def _handleKeyboardMove(self, current: TabItem, key: int):
        enabled_items = [it for it in self.items if it.isEnabled() and not it.isHidden()]
        if not enabled_items or current not in enabled_items:
            return
        idx = enabled_items.index(current)
        if key == Qt.Key_Left:
            target = enabled_items[(idx - 1) % len(enabled_items)]
        elif key == Qt.Key_Right:
            target = enabled_items[(idx + 1) % len(enabled_items)]
        elif key == Qt.Key_Home:
            target = enabled_items[0]
        elif key == Qt.Key_End:
            target = enabled_items[-1]
        else:
            return
        target.setFocus(Qt.OtherFocusReason)
        self._activateItem(target)
        self.ensureWidgetVisible(target)

    def setCurrentIndex(self, index: int):
        """Set active tab index safely, supporting -1 when empty."""
        if not self.items or index < 0:
            for item in self.items:
                item.setSelected(False)
            self._currentIndex = -1
            self._relayoutTabs()
            self.update()
            return

        if index >= len(self.items):
            return

        if index == self._currentIndex and self.items[index].isSelected:
            return

        for i, item in enumerate(self.items):
            item.setSelected(i == index)

        self._currentIndex = index
        self._relayoutTabs()
        self.update()

    def removeTab(self, index: int):
        """Remove tab at index and synchronize current selection and signal."""
        if not 0 <= index < len(self.items):
            return

        old_current = self._currentIndex
        item = self.items.pop(index)
        route_key = item.routeKey()
        self.itemMap.pop(route_key, None)
        self.itemLayout.removeWidget(item)
        qrouter.remove(route_key)
        item.hide()
        item.deleteLater()

        new_count = len(self.items)
        if new_count == 0:
            self._currentIndex = -1
            self.currentChanged.emit(-1)
        elif index < old_current:
            self._currentIndex = old_current - 1
            for i, it in enumerate(self.items):
                it.setSelected(i == self._currentIndex)
        elif index == old_current:
            new_index = min(index, new_count - 1)
            self._currentIndex = new_index
            for i, it in enumerate(self.items):
                it.setSelected(i == new_index)
            self.currentChanged.emit(new_index)

        self._relayoutTabs()
        self.update()

    @checkIndex(False)
    def isTabVisible(self, index: int) -> bool:
        """Return whether the tab at index is visible."""
        return not self.tabItem(index).isHidden()

    @checkIndex()
    def setTabVisible(self, index: int, isVisible: bool):
        """Set visibility of the tab at index and keep active tab valid."""
        item = self.tabItem(index)
        item.setVisible(bool(isVisible))

        if isVisible and self._currentIndex < 0:
            self.setCurrentIndex(index)
            self.currentChanged.emit(index)
        elif not isVisible and index == self._currentIndex:
            next_idx = next(
                (i for i, it in enumerate(self.items) if not it.isHidden() and it.isEnabled()),
                -1,
            )
            self.setCurrentIndex(next_idx)
            self.currentChanged.emit(next_idx)
        self._relayoutTabs()

    @checkIndex()
    def setTabText(self, index: int, text: str):
        """Set tab text and keep accessible name and tooltip synchronized."""
        item = self.tabItem(index)
        item.setText(text)
        _set_auto_accessible_name(item, text)
        _set_auto_tooltip(item, text)
        if isinstance(item, _RoundTabItem):
            item._refreshCloseButtonA11y()
        self._relayoutTabs()

    def clear(self):
        """Remove all tabs and emit currentChanged(-1) once if non-empty."""
        if not self.items:
            return
        while self.items:
            item = self.items.pop()
            route_key = item.routeKey()
            self.itemMap.pop(route_key, None)
            self.itemLayout.removeWidget(item)
            qrouter.remove(route_key)
            item.hide()
            item.deleteLater()
        self._currentIndex = -1
        self._relayoutTabs()
        self.currentChanged.emit(-1)
        self.update()

    def tabRect(self, index: int) -> QRect:
        """Return the geometry of the tab item inside the view."""
        if not 0 <= index < len(self.items):
            return QRect()
        return self.items[index].geometry()

    def _swapItem(self, index: int):
        if not 0 <= index < len(self.items) or not 0 <= self._currentIndex < len(self.items):
            return
        old_index = self._currentIndex
        swapped_item = self.tabItem(index)
        x = self.tabRect(old_index).x()
        self.items[old_index], self.items[index] = self.items[index], self.items[old_index]
        self._currentIndex = index
        swapped_item.slideTo(x)
        self.tabMoved.emit(old_index, index)

    def paintEvent(self, e):
        """Paint subtle rounded pill-strip background without harsh vertical dividers."""
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing)
        spec = control_state_spec(self, SurfaceRole.NAV, disabled=not self.isEnabled())
        bg = spec.background
        if bg.alpha() > 0 or spec.highContrast:
            painter.setPen(QPen(spec.border, spec.borderWidth) if spec.highContrast else Qt.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(
                QRectF(self.viewport().rect()).adjusted(2, 2, -2, -2),
                min(18.0, (self.height() - 4) / 2.0),
                min(18.0, (self.height() - 4) / 2.0),
            )

    tabRadius = Property(int, tabBorderRadius, setTabBorderRadius)
    tabSpacingPx = Property(int, tabSpacing, setTabSpacing)


class RoundTabWidget(TabWidget):
    """Tab widget pairing RoundTabBar with a QStackedWidget and full switch/close synchronization."""

    tabMoved = Signal(int, int)

    def __init__(self, parent: Optional[QWidget] = None, autoClose: bool = False) -> None:
        """Initialize RoundTabWidget.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        autoClose: bool, default False
            When True, clicking a tab close button removes the tab and its page automatically.
        """
        super().__init__(parent=parent)
        self._autoClose = bool(autoClose)
        self.setTabBar(RoundTabBar(self))
        self.vBoxLayout.setSpacing(6)
        self._refreshAccessibleTexts()

    def _refreshAccessibleTexts(self):
        if _is_zh_locale(self):
            _set_auto_accessible_name(self, "圆角标签页")
            _set_auto_accessible_description(self, "包含标签栏与对应内容页面的选项卡容器")
        else:
            _set_auto_accessible_name(self, "Round tab widget")
            _set_auto_accessible_description(
                self, "Tabbed container pairing the tab bar with stacked content pages"
            )
        if isinstance(self.tabBar, RoundTabBar):
            self.tabBar._refreshAccessibleTexts()

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshAccessibleTexts()
        super().changeEvent(e)

    def isAutoCloseEnabled(self) -> bool:
        """Return whether tabCloseRequested automatically removes the tab and page."""
        return self._autoClose

    def setAutoCloseEnabled(self, enabled: bool):
        """Enable or disable automatic removal when a tab close button is clicked."""
        self._autoClose = bool(enabled)

    def insertTab(
        self,
        index: int,
        widget: QWidget,
        label: str,
        icon: Union[QIcon, str, FluentIconBase] = None,
        routeKey: str = None,
    ) -> int:
        """Insert a page and matching rounded tab at index, keeping stack and tab bar synchronized."""
        if self.stackedWidget.indexOf(widget) >= 0:
            return -1

        count = self.stackedWidget.count()
        if index < 0 or index > count:
            index = count

        route_key = routeKey or uuid4().hex
        # Reject duplicates before reparenting the page or changing the stack.
        if route_key in self.tabBar.itemMap:
            raise ValueError(f"Duplicate tab route key: {route_key}")
        widget.setProperty("routeKey", route_key)

        self.stackedWidget.insertWidget(index, widget)
        self.tabBar.insertTab(index, route_key, label, icon)

        # Ensure stacked widget matches active tab after insertion
        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)

        return self.stackedWidget.indexOf(widget)

    def removeTab(self, index: int):
        """Remove tab and page at index, synchronizing current index between bar and stack."""
        if not 0 <= index < self.stackedWidget.count():
            return

        page = self.stackedWidget.widget(index)
        self.stackedWidget.removeWidget(page)
        self.tabBar.removeTab(index)

        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)

    def closeTab(self, index: int):
        """Close the tab at index via removeTab."""
        self.removeTab(index)

    def clear(self):
        """Remove all tabs and pages without deleting page widgets."""
        while self.stackedWidget.count() > 0:
            self.stackedWidget.removeWidget(self.stackedWidget.widget(0))
        self.tabBar.clear()

    def setCurrentIndex(self, index: int):
        """Set active tab and page index safely."""
        if not 0 <= index < self.stackedWidget.count():
            if index == -1 and self.stackedWidget.count() == 0:
                self.tabBar.setCurrentIndex(-1)
            return
        changed = index != self.stackedWidget.currentIndex()
        self.tabBar.blockSignals(True)
        self.tabBar.setCurrentIndex(index)
        self.tabBar.blockSignals(False)
        self.stackedWidget.setCurrentIndex(index)
        if changed:
            self.currentChanged.emit(index)

    def setTabBorderRadius(self, radius: int):
        """Set corner radius on the inner RoundTabBar."""
        if isinstance(self.tabBar, RoundTabBar):
            self.tabBar.setTabBorderRadius(radius)

    def tabBorderRadius(self) -> int:
        """Return corner radius of the inner RoundTabBar."""
        return self.tabBar.tabBorderRadius() if isinstance(self.tabBar, RoundTabBar) else 0

    def _connectTabBarSignalToSlot(self):
        self.tabBar.tabCloseRequested.connect(self._onTabCloseRequested)
        self.tabBar.tabBarClicked.connect(self.tabBarClicked)
        self.tabBar.tabBarDoubleClicked.connect(self.tabBarDoubleClicked)
        self.tabBar.tabAddRequested.connect(self.tabAddRequested)
        self.tabBar.currentChanged.connect(self._onCurrentTabChanged)
        self.tabBar.tabMoved.connect(self._onTabMoved)

    def _onTabCloseRequested(self, index: int):
        page = self.stackedWidget.widget(index)
        self.tabCloseRequested.emit(index)
        # A consumer may already have removed or moved the requested page.
        if self._autoClose and page is not None:
            self.removeTab(self.stackedWidget.indexOf(page))

    def _onTabMoved(self, fromIndex: int, toIndex: int):
        widget = self.stackedWidget.widget(fromIndex)
        if widget is None:
            return
        self.stackedWidget.removeWidget(widget)
        self.stackedWidget.insertWidget(toIndex, widget)
        bar_idx = self.tabBar.currentIndex()
        if 0 <= bar_idx < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(bar_idx)
        self.tabMoved.emit(fromIndex, toIndex)

    def _onCurrentTabChanged(self, index: int):
        if 0 <= index < self.stackedWidget.count():
            self.stackedWidget.setCurrentIndex(index)
        self.currentChanged.emit(index)
