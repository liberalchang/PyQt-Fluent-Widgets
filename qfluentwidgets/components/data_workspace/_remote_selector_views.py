# coding:utf-8
"""Private view helpers for the remote selector (delegate + full selection popup).

Kept in a private module so ``remote_selector.py`` stays focused on state,
caching, and request lifecycle. Nothing here is part of the public API.
"""

from __future__ import annotations

from typing import Optional
import weakref

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    semanticColor,
)
from ...common.material_surface import (
    control_state_spec,
    is_high_contrast,
)
from ..widgets._m3_utils import isQtValid
from ..widgets.label import CaptionLabel, StrongBodyLabel


def _is_checked_state(value) -> bool:
    if value is None:
        return False
    if value == Qt.CheckState.Checked:
        return True
    try:
        return int(value) == int(Qt.CheckState.Checked.value)
    except (TypeError, ValueError, AttributeError):
        return False


class _RemoteOptionDelegate(QStyledItemDelegate):
    """Paints real checkbox (multi) / radio (single) indicators per row.

    Focus, current-row highlight, checked, disabled, and invalid states use
    independent visual channels so the selection accent never doubles as the
    keyboard highlight.
    """

    ROW_HEIGHT = 34

    def __init__(self, selector: "QWidget"):
        super().__init__(selector)
        self._selectorRef = weakref.ref(selector)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        height = max(self.ROW_HEIGHT, int(option.fontMetrics.height()) + 14)
        return QSize(max(0, int(option.rect.width())), height)

    def editorEvent(self, event, model, option, index) -> bool:
        # Selection/toggling is owned exclusively by RemoteSearchSelector so
        # Qt's default checkbox click handling never desynchronizes state.
        return False

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        selector = self._selectorRef()
        if selector is None or not isQtValid(selector):
            return
        opt = index.data(Qt.ItemDataRole.UserRole + 1)
        if opt is None or not hasattr(opt, "id"):
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(option.rect).adjusted(2.0, 1.0, -2.0, -1.0)
        radius = 4.0

        accent = semanticColor(SemanticColor.ACCENT, widget=selector)
        text_on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=selector)
        text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=selector)
        text_disabled = semanticColor(SemanticColor.TEXT_DISABLED, widget=selector)
        error = semanticColor(SemanticColor.ERROR, widget=selector)
        error_bg = semanticColor(SemanticColor.ERROR_BG, widget=selector)
        border_strong = semanticColor(SemanticColor.BORDER_STRONG, widget=selector)
        border_disabled = semanticColor(SemanticColor.BORDER_DISABLED, widget=selector)
        border_subtle = semanticColor(SemanticColor.BORDER_SUBTLE, widget=selector)
        bg_hover = semanticColor(SemanticColor.BG_HOVER, widget=selector)
        bg_current = semanticColor(SemanticColor.BG_ALT, widget=selector)
        bg_disabled = semanticColor(SemanticColor.BG_DISABLED, widget=selector)
        focus_ring = semanticColor(SemanticColor.FOCUS_RING, widget=selector)
        hc = is_high_contrast(selector)

        is_current = bool(option.state & QStyle.StateFlag.State_Selected)
        is_focus = bool(option.state & QStyle.StateFlag.State_HasFocus)
        is_hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        is_checked = _is_checked_state(index.data(Qt.ItemDataRole.CheckStateRole))
        is_invalid = bool(getattr(opt, "invalid", False))
        is_enabled = bool(getattr(opt, "enabled", True)) and not is_invalid
        mode = "single" if getattr(selector, "mode", lambda: "multi")() == "single" else "multi"

        # 1) Current-row / hover highlight: neutral tint, never accent-filled,
        #    so it cannot be mistaken for a checked indicator.
        if is_current:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg_current)
            painter.drawRoundedRect(rect, radius, radius)
            if is_focus:
                pen = QPen(focus_ring)
                pen.setWidthF(2.4 if hc else 1.6)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), radius, radius)
        elif is_hover and is_enabled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg_hover)
            painter.drawRoundedRect(rect, radius, radius)

        # 2) Invalid rows get an error side bar in addition to the error text,
        #    error-tinted indicator, and localized badge text.
        if is_invalid:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(error)
            bar = QRectF(rect.left() + 1.5, rect.top() + 5.0, 3.0, max(0.0, rect.height() - 10.0))
            painter.drawRoundedRect(bar, 1.5, 1.5)

        # 3) Real indicator: checkbox in multi mode, radio in single mode.
        ind_size = 18.0
        ind_left = rect.left() + (13.0 if is_invalid else 10.0)
        ind_rect = QRectF(
            ind_left,
            rect.center().y() - ind_size / 2.0,
            ind_size,
            ind_size,
        )
        if is_invalid:
            ind_border = error
            ind_fill = error if is_checked else QColor(error_bg)
        elif not is_enabled:
            ind_border = border_disabled
            ind_fill = bg_disabled if is_checked else None
        else:
            ind_border = accent if is_checked else border_strong
            ind_fill = accent if is_checked else None

        ind_pen = QPen(ind_border)
        ind_pen.setWidthF(2.0 if hc else 1.5)
        painter.setPen(ind_pen)
        if ind_fill is None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
        else:
            painter.setBrush(ind_fill)
        shape_rect = ind_rect.adjusted(0.9, 0.9, -0.9, -0.9)
        if mode == "single":
            painter.drawEllipse(shape_rect)
        else:
            painter.drawRoundedRect(shape_rect, 3.5, 3.5)

        if is_checked:
            if is_invalid:
                mark_color = QColor(text_on_accent)
            elif not is_enabled:
                mark_color = QColor(text_disabled)
            else:
                mark_color = QColor(text_on_accent)
            if mode == "single":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(mark_color)
                painter.drawEllipse(ind_rect.center(), 4.0, 4.0)
            else:
                mark_pen = QPen(mark_color)
                mark_pen.setWidthF(2.0)
                mark_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                mark_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(mark_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                x0 = ind_rect.left() + 4.3
                y_mid = ind_rect.center().y() + 0.4
                x1 = ind_rect.left() + 7.6
                y_low = ind_rect.bottom() - 4.6
                x2 = ind_rect.right() - 4.2
                y_high = ind_rect.top() + 4.9
                painter.drawLine(QPointF(x0, y_mid), QPointF(x1, y_low))
                painter.drawLine(QPointF(x1, y_low), QPointF(x2, y_high))

        # 4) Text: status conveyed by color + localized badge words in the
        #    display string, without ASCII markers.
        if is_invalid:
            text_color = error
        elif not is_enabled:
            text_color = text_disabled
        else:
            text_color = text_primary
        painter.setPen(text_color)
        font = option.font
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_left = ind_rect.right() + 10.0
        text_rect = QRectF(
            text_left,
            rect.top() + 4.0,
            max(0.0, rect.right() - text_left - 8.0),
            max(0.0, rect.height() - 8.0),
        )
        display = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        elided = fm.elidedText(display, Qt.TextElideMode.ElideRight, max(0, int(text_rect.width())))
        painter.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            elided,
        )

        # 5) Subtle row separator.
        separator = QPen(border_subtle)
        separator.setWidthF(1.0)
        painter.setPen(separator)
        painter.drawLine(
            QPointF(option.rect.left() + 8.0, option.rect.bottom() - 0.5),
            QPointF(option.rect.right() - 8.0, option.rect.bottom() - 0.5),
        )
        painter.restore()


class _SelectedListWidget(QListWidget):
    """Keyboard-operable full list of selected options."""

    removeRowRequested = Signal(int)
    dismissRequested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.setUniformItemSizes(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSpacing(0)
        self.setAlternatingRowColors(False)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.dismissRequested.emit()
            event.accept()
            return
        if key in (
            Qt.Key.Key_Delete,
            Qt.Key.Key_Backspace,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            row = self.currentRow()
            if row >= 0:
                self.removeRowRequested.emit(row)
            event.accept()
            return
        super().keyPressEvent(event)


class _SelectedOptionsPopup(QFrame):
    """Popup anchored to the overflow button listing every selected option."""

    def __init__(self, selector, anchor: QWidget):
        super().__init__(
            selector,
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint,
        )
        self._selectorRef = weakref.ref(selector)
        self._anchorRef = weakref.ref(anchor)
        self.setObjectName(f"{selector.objectName()}_selectedListPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        self.titleLabel = StrongBodyLabel(self)
        self.titleLabel.setObjectName(f"{self.objectName()}_titleLabel")
        self.hintLabel = CaptionLabel(self)
        self.hintLabel.setObjectName(f"{self.objectName()}_hintLabel")
        self.hintLabel.setWordWrap(True)
        self.listWidget = _SelectedListWidget(self)
        self.listWidget.setObjectName(f"{self.objectName()}_list")
        self.selectedList = self.listWidget

        layout.addWidget(self.titleLabel)
        layout.addWidget(self.hintLabel)
        layout.addWidget(self.listWidget, 1)

        self.listWidget.removeRowRequested.connect(self._onRemoveRow)
        self.listWidget.dismissRequested.connect(self._onDismiss)
        self.listWidget.itemClicked.connect(self._onItemClicked)

        delegate = getattr(selector, "_optionDelegate", None)
        if delegate is not None:
            self.listWidget.setItemDelegate(delegate)

        self._applyStyle()
        self._applyTexts()
        self.refresh()

    def _selector(self):
        sel = self._selectorRef()
        if sel is None or not isQtValid(sel):
            return None
        return sel

    def _applyStyle(self) -> None:
        sel = self._selector()
        if sel is None:
            return
        card_spec = control_state_spec(sel, "card")
        input_spec = control_state_spec(sel, "input")
        text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=sel)
        text_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, widget=sel)
        bw = 2 if is_high_contrast(sel) else 1
        self.setStyleSheet(
            f"QFrame#{self.objectName()} {{"
            f"  background-color: {colorToQss(card_spec.background)};"
            f"  border: {bw}px solid {colorToQss(card_spec.border)};"
            f"  border-radius: 8px;"
            f"}}"
        )
        self.titleLabel.setStyleSheet(
            f"color: {colorToQss(text_primary)}; background: transparent; border: none;"
        )
        self.hintLabel.setStyleSheet(
            f"color: {colorToQss(text_secondary)}; background: transparent; border: none;"
        )
        self.listWidget.setStyleSheet(
            f"QListWidget#{self.listWidget.objectName()} {{"
            f"  background-color: {colorToQss(input_spec.background)};"
            f"  color: {colorToQss(text_primary)};"
            f"  border: {bw}px solid {colorToQss(input_spec.border)};"
            f"  border-radius: 6px;"
            f"  outline: 0;"
            f"}}"
        )

    def _applyTexts(self) -> None:
        sel = self._selector()
        if sel is None:
            return
        count = len(sel.selectedIds())
        self.titleLabel.setText(sel._tr("selected_list_title", count=count))
        hint = sel._tr("selected_list_hint")
        self.hintLabel.setText(hint)
        self.hintLabel.setToolTip(hint)
        self.listWidget.setAccessibleName(sel._tr("selected_list_a11y"))
        self.listWidget.setToolTip(hint)
        self.setAccessibleName(sel._tr("selected_list_a11y"))

    def refresh(self) -> None:
        sel = self._selector()
        if sel is None:
            return
        prev_row = self.listWidget.currentRow()
        self.listWidget.blockSignals(True)
        self.listWidget.clear()
        options = sel.selectedOptions()
        for opt in options:
            item = QListWidgetItem(sel._option_display_text(opt))
            item.setData(Qt.ItemDataRole.UserRole, opt.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, opt)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            item.setData(Qt.ItemDataRole.CheckStateRole, Qt.CheckState.Checked)
            a11y_name, a11y_desc = sel._option_a11y_texts(opt)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, a11y_name)
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, a11y_desc)
            item.setToolTip(sel._option_tooltip_text(opt))
            self.listWidget.addItem(item)
        count = self.listWidget.count()
        if count > 0:
            restore = prev_row if 0 <= prev_row < count else min(max(prev_row, 0), count - 1)
            self.listWidget.setCurrentRow(restore)
        self.listWidget.blockSignals(False)
        self._applyStyle()
        self._applyTexts()
        if count == 0 and self.isVisible():
            self._dismiss()

    def _onRemoveRow(self, row: int) -> None:
        sel = self._selector()
        if sel is None:
            return
        item = self.listWidget.item(row)
        if item is None:
            return
        opt_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not opt_id:
            return
        sel.deselectById(opt_id)
        if sel.disposed():
            return
        if sel.selectedIds() and self.isVisible():
            self.listWidget.setFocus(Qt.FocusReason.OtherFocusReason)

    def _onItemClicked(self, item: QListWidgetItem) -> None:
        row = self.listWidget.row(item)
        if row >= 0:
            self._onRemoveRow(row)

    def _dismiss(self) -> None:
        self._onDismiss()
        # The row may already have closed the popup after the last removal.
        if self.isVisible():
            self.close()

    def _onDismiss(self) -> None:
        sel = self._selector()
        anchor = self._anchorRef()
        if sel is not None and not sel.disposed():
            sel._focus_after_selected_list_closed(anchor)
        if self.isVisible():
            self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self._onDismiss()
            event.accept()
            return
        if key in (
            Qt.Key.Key_Delete,
            Qt.Key.Key_Backspace,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            row = self.listWidget.currentRow()
            if row >= 0:
                self._onRemoveRow(row)
            event.accept()
            return
        if key in (
            Qt.Key.Key_Down,
            Qt.Key.Key_Up,
            Qt.Key.Key_Home,
            Qt.Key.Key_End,
        ):
            count = self.listWidget.count()
            if count > 0:
                cur = self.listWidget.currentRow()
                if key == Qt.Key.Key_Home:
                    nxt = 0
                elif key == Qt.Key.Key_End:
                    nxt = count - 1
                elif key == Qt.Key.Key_Down:
                    nxt = min(count - 1, max(0, cur) + 1)
                else:
                    nxt = max(0, cur - 1) if cur > 0 else 0
                self.listWidget.setCurrentRow(nxt)
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        sel = self._selector()
        if sel is not None:
            sel._on_selected_list_popup_closed(self)
        super().closeEvent(event)

    def showAt(self, anchor: QWidget) -> None:
        sel = self._selector()
        if sel is None:
            return
        count = max(1, len(sel.selectedIds()))
        row_h = _RemoteOptionDelegate.ROW_HEIGHT
        height = min(390, 96 + count * row_h)
        width = 360
        self.resize(width, height)
        parent = anchor if anchor is not None and isQtValid(anchor) else sel
        try:
            pos = parent.mapToGlobal(QPoint(10, parent.height() + 4))
        except RuntimeError:
            pos = QPoint(0, 0)
        screen = None
        try:
            from PySide6.QtGui import QGuiApplication

            screen = QGuiApplication.screenAt(pos)
        except Exception:
            screen = None
        if screen is not None:
            avail = screen.availableGeometry()
            if pos.x() + self.width() > avail.right():
                pos.setX(max(avail.left(), avail.right() - self.width()))
            if pos.y() + self.height() > avail.bottom():
                pos.setY(max(avail.top(), pos.y() - parent.height() - self.height() - 8))
        self.move(pos)
        self.show()
        self.raise_()
        self.activateWindow()
        self.listWidget.setFocus(Qt.FocusReason.PopupFocusReason)


__all__ = [
    "_RemoteOptionDelegate",
    "_SelectedListWidget",
    "_SelectedOptionsPopup",
]
