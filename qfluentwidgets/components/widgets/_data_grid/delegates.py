# coding:utf-8
"""Header view and item delegates for FluentDataGrid."""
from decimal import Decimal
import math
from typing import Any, Set

from PySide6.QtCore import QAbstractItemModel, QEvent, QModelIndex, QObject, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QWidget,
)

from ....common.design_tokens import SemanticColor, designMetric, semanticColor
from ....common.font import getFont
from ..check_box import CheckBoxIcon
from ..line_edit import LineEdit
from ..number_box import NumberBox
from ..table_view import (
    SortableHeaderView,
    TableItemDelegate,
    TableView,
    _configure_inline_editor_surface,
    _get_data_surface_cache,
    _row_color_from_cache,
)
from .types import (
    ColumnSpecRole,
    ColumnTypeRole,
    DataColumn,
    DataColumnType,
    RawValueRole,
    _resolveStatusAppearance,
)


class _DataGridHeaderView(SortableHeaderView):
    """Sortable header supporting a dedicated non-sortable checkbox column with select-all-visible state."""

    selectAllToggled = Signal()

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._checkColumnIndex = -1
        self._headerCheckState = Qt.Unchecked

    def setCheckColumnIndex(self, col: int):
        self._checkColumnIndex = int(col)
        self.viewport().update()

    def checkColumnIndex(self) -> int:
        return self._checkColumnIndex

    def setHeaderCheckState(self, state: Qt.CheckState):
        if state != self._headerCheckState:
            self._headerCheckState = state
            self.viewport().update()

    def headerCheckState(self) -> Qt.CheckState:
        return self._headerCheckState

    def _on_section_clicked(self, logical_index: int):
        if logical_index == self._checkColumnIndex:
            self.selectAllToggled.emit()
            return
        super()._on_section_clicked(logical_index)

    def paintSection(self, painter: QPainter, rect: QRect, logical_index: int):
        super().paintSection(painter, rect, logical_index)
        if logical_index != self._checkColumnIndex:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        size = 18.0
        x = rect.center().x() - size / 2.0 + 0.5
        y = rect.center().y() - size / 2.0 + 0.5
        box = QRectF(x, y, size, size)
        r = 4.0
        if self._headerCheckState == Qt.Unchecked:
            painter.setBrush(semanticColor(SemanticColor.BG_SURFACE, widget=self))
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_STRONG, widget=self), 1.0))
            painter.drawRoundedRect(box, r, r)
        else:
            accent = semanticColor(SemanticColor.ACCENT, widget=self)
            painter.setBrush(accent)
            painter.setPen(QPen(accent, 1.0))
            painter.drawRoundedRect(box, r, r)
            if self._headerCheckState == Qt.Checked:
                CheckBoxIcon.ACCEPT.render(painter, box)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, box)
        painter.restore()


class DataGridDelegateBase(TableItemDelegate):
    """Base delegate for FluentDataGrid using M2 semantic colors and clean row painting."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.margin = 1

    def _paintRowBackgroundAndCheck(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.save()
        painter.setPen(Qt.NoPen)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setClipping(True)
        painter.setClipRect(option.rect)

        view = self.parent()
        is_hover = self.hoverRow == index.row()
        is_pressed = self.pressedRow == index.row()
        is_selected = (index.row() in self.selectedRows) or bool(option.state & QStyle.State_Selected)
        is_alternate = (
            view is not None
            and hasattr(view, "alternatingRowColors")
            and view.alternatingRowColors()
            and (index.row() % 2 == 1)
        )

        bg_role = index.data(Qt.BackgroundRole)
        cache = _get_data_surface_cache(view)
        if bg_role:
            painter.setBrush(bg_role)
            self._drawBackground(painter, option, index)
        else:
            row_color = _row_color_from_cache(
                cache,
                is_selected=is_selected,
                is_pressed=is_pressed,
                is_hover=is_hover,
                is_alternate=is_alternate,
            )
            if row_color is not None and row_color.alpha() > 0:
                painter.setBrush(row_color)
                self._drawBackground(painter, option, index)
            else:
                base_bg = cache["normal"]
                # Only paint normal cell fill when opaque; translucent surfaces are painted once by viewport
                if base_bg.alpha() >= 255:
                    painter.setBrush(base_bg)
                    self._drawBackground(painter, option, index)

        if is_selected and index.column() == 0:
            y, h = option.rect.y(), option.rect.height()
            ph = max(4, round(0.24 * h))
            painter.setBrush(cache["focusRing"] if cache["hc"] else cache["accent"])
            painter.drawRoundedRect(3, y + ph, 3, max(4, h - 2 * ph), 1.5, 1.5)

        # Subtle horizontal divider (opt-out via showHorizontalGridLines property)
        show_h = getattr(view, "_qfwShowHorizontalGridLines", True) if view is not None else True
        show_v = getattr(view, "_qfwShowVerticalGridLines", False) if view is not None else False
        if show_h or show_v:
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_SUBTLE, widget=view), 1.0))
            if show_h:
                painter.drawLine(option.rect.left(), option.rect.bottom(), option.rect.right(), option.rect.bottom())
            if show_v:
                painter.drawLine(option.rect.right(), option.rect.top(), option.rect.right(), option.rect.bottom())
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if (
            index.isValid()
            and index.flags() & Qt.ItemIsUserCheckable
            and index.data(Qt.CheckStateRole) is not None
        ):
            # Support clicking anywhere inside the centered check cell or pressing Space
            if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                if option.rect.contains(event.position().toPoint() if hasattr(event, "position") else event.pos()):
                    cur = Qt.CheckState(index.data(Qt.CheckStateRole))
                    new_state = Qt.Unchecked if cur == Qt.Checked else Qt.Checked
                    return bool(model.setData(index, new_state, Qt.CheckStateRole))
            if event.type() == QEvent.KeyPress and event.key() == Qt.Key_Space:
                cur = Qt.CheckState(index.data(Qt.CheckStateRole))
                new_state = Qt.Unchecked if cur == Qt.Checked else Qt.Checked
                return bool(model.setData(index, new_state, Qt.CheckStateRole))
        return super().editorEvent(event, model, option, index)

    def _drawCenteredCheckBox(self, painter: QPainter, rect: QRect, state: Qt.CheckState):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        size = 18.0
        box = QRectF(
            rect.center().x() - size / 2.0 + 0.5,
            rect.center().y() - size / 2.0 + 0.5,
            size,
            size,
        )
        r = 4.0
        view = self.parent()
        if state == Qt.Unchecked:
            painter.setBrush(semanticColor(SemanticColor.BG_SURFACE, widget=view))
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_STRONG, widget=view), 1.0))
            painter.drawRoundedRect(box, r, r)
        else:
            accent = semanticColor(SemanticColor.ACCENT, widget=view)
            painter.setBrush(accent)
            painter.setPen(QPen(accent, 1.0))
            painter.drawRoundedRect(box, r, r)
            if state == Qt.Checked:
                CheckBoxIcon.ACCEPT.render(painter, box)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, box)
        painter.restore()

    def initStyleOption(self, option: QStyleOptionViewItem, index: QModelIndex):
        QStyledItemDelegate.initStyleOption(self, option, index)
        view = self.parent()
        font_size = designMetric("gridFontSize", view, 13)
        option.font = index.data(Qt.FontRole) or getFont(font_size)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=view)
        if not (option.state & QStyle.State_Enabled):
            fg = semanticColor(SemanticColor.TEXT_DISABLED, widget=view)
        brush = index.data(Qt.ForegroundRole)
        if brush is not None:
            fg = QBrush(brush).color()
        option.palette.setColor(QPalette.Text, fg)
        option.palette.setColor(QPalette.HighlightedText, fg)


class DataGridTextDelegate(DataGridDelegateBase):
    """Default text delegate for FluentDataGrid cells."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        self._paintRowBackgroundAndCheck(painter, option, index)

        col_type = index.data(ColumnTypeRole)
        check_state = index.data(Qt.CheckStateRole)
        if check_state is not None and col_type == DataColumnType.BOOLEAN:
            self._drawCenteredCheckBox(painter, option.rect, Qt.CheckState(check_state))
            return

        painter.save()
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        painter.setFont(opt.font)
        painter.setPen(opt.palette.color(QPalette.Text))
        text_rect = opt.rect.adjusted(10, 0, -10, 0)
        align = Qt.Alignment(opt.displayAlignment) if opt.displayAlignment else (Qt.AlignLeft | Qt.AlignVCenter)
        text = str(opt.text or "")
        elided = opt.fontMetrics.elidedText(text, Qt.ElideRight, max(0, text_rect.width()))
        painter.drawText(text_rect, int(align), elided)
        painter.restore()


class _NumberEditorEventFilter(QObject):
    """Forward Return/Enter/Escape/Tab from NumberBox's internal lineEdit to item delegate."""

    def __init__(self, delegate: QAbstractItemDelegate, editor: QWidget):
        super().__init__(editor)
        self._delegate = delegate
        self._editor = editor

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.SubmitModelCache)
                return True
            if key == Qt.Key_Escape:
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.RevertModelCache)
                return True
            if key == Qt.Key_Tab:
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.EditNextItem)
                return True
            if key == Qt.Key_Backtab:
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.EditPreviousItem)
                return True
        return False


class DataGridNumberDelegate(DataGridTextDelegate):
    """Numeric delegate with right alignment, lossless editing, and NumberBox keyboard commit."""

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        spec = index.data(ColumnSpecRole)
        raw = index.data(RawValueRole)
        decimals = 0
        minimum = -1e18
        maximum = 1e18
        step = 1.0
        if isinstance(spec, DataColumn):
            if spec.decimals is not None:
                decimals = spec.decimals
            elif isinstance(raw, float):
                decimals = 2
            if spec.minimum is not None:
                minimum = spec.minimum
            if spec.maximum is not None:
                maximum = spec.maximum
            step = spec.step

        init_val = 0.0
        if raw is not None and not isinstance(raw, bool) and isinstance(raw, (int, float, Decimal)):
            try:
                cand = float(raw)
                if math.isfinite(cand):
                    init_val = cand
                    if isinstance(spec, DataColumn):
                        if spec.minimum is None and cand < minimum:
                            minimum = cand - abs(cand) - 1.0
                        if spec.maximum is None and cand > maximum:
                            maximum = cand + abs(cand) + 1.0
            except (OverflowError, ValueError, TypeError):
                pass
        box = NumberBox(
            parent=parent,
            value=init_val,
            minimum=minimum,
            maximum=maximum,
            step=step,
            decimals=decimals,
            clampOnOutOfRange=False,
        )
        # Forward Enter/Escape/Tab from internal QLineEdit so view commits/closes properly
        filt = _NumberEditorEventFilter(self, box)
        box.lineEdit().installEventFilter(filt)
        _configure_inline_editor_surface(box)
        _configure_inline_editor_surface(box.lineEdit())
        return box

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        if isinstance(editor, NumberBox):
            raw = index.data(RawValueRole)
            if raw is None or isinstance(raw, bool):
                exact_text = ""
                editor.lineEdit().clear()
            elif isinstance(raw, int):
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            elif isinstance(raw, Decimal):
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            elif isinstance(raw, float):
                exact_text = repr(raw) if math.isfinite(raw) else str(raw)
                editor.lineEdit().setText(exact_text)
            else:
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            editor.setProperty("_m4_initial_text", exact_text)
            editor.lineEdit().selectAll()
        else:
            super().setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        if isinstance(editor, NumberBox):
            text = editor.lineEdit().text().strip()
            initial = editor.property("_m4_initial_text")
            if initial is not None and text == str(initial).strip():
                # User left editor untouched; avoid rounding/clamping/rewriting original value
                return
            model.setData(index, text, Qt.EditRole)
        else:
            super().setModelData(editor, model, index)


class DataGridDateDelegate(DataGridTextDelegate):
    """Date/datetime delegate formatting dates and preserving untouched values (including seconds)."""

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        editor = LineEdit(parent)
        editor.setProperty("transparent", False)
        editor.setClearButtonEnabled(True)
        _configure_inline_editor_surface(editor)
        return editor

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        if isinstance(editor, LineEdit):
            text = str(index.data(Qt.EditRole) or "")
            editor.setText(text)
            editor.setProperty("_m4_initial_text", text)
            editor.selectAll()
        else:
            super().setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        if isinstance(editor, LineEdit):
            text = editor.text().strip()
            initial = editor.property("_m4_initial_text")
            if initial is not None and text == str(initial).strip():
                # Skip writeback when unmodified so hidden sub-units (e.g. seconds) are never wiped
                return
            model.setData(index, text, Qt.EditRole)
        else:
            super().setModelData(editor, model, index)


class DataGridStatusDelegate(DataGridDelegateBase):
    """Semantic status pill delegate (dot + text, never color alone)."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        self._paintRowBackgroundAndCheck(painter, option, index)

        raw = index.data(RawValueRole)
        if raw is None:
            raw = index.data(Qt.DisplayRole)
        spec = index.data(ColumnSpecRole)
        view = self.parent()
        label, _level, fg, bg = _resolveStatusAppearance(raw, spec if isinstance(spec, DataColumn) else None, widget=view)
        if not label:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        font_size = designMetric("badgeFontSize", view, 12)
        font = getFont(font_size)
        painter.setFont(font)
        fm = painter.fontMetrics()

        badge_h = min(max(18, option.rect.height() - 8), designMetric("badgeHeight", view, 24))
        pad_x = designMetric("badgePaddingX", view, 8)
        dot_size = designMetric("badgeDotSize", view, 6)
        gap = designMetric("badgeGap", view, 5)
        avail_w = max(24, option.rect.width() - 12)
        text_avail = max(8, avail_w - pad_x * 2 - dot_size - gap)
        display_text = fm.elidedText(label, Qt.ElideRight, text_avail)
        text_w = fm.horizontalAdvance(display_text)
        badge_w = min(avail_w, pad_x * 2 + dot_size + gap + text_w)

        x = option.rect.center().x() - badge_w / 2.0
        y = option.rect.center().y() - badge_h / 2.0
        pill = QRectF(x, y, badge_w, badge_h)

        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(pill, badge_h / 2.0, badge_h / 2.0)

        dot_x = pill.left() + pad_x
        dot_y = pill.center().y() - dot_size / 2.0
        painter.setBrush(fg)
        painter.drawEllipse(QRectF(dot_x, dot_y, dot_size, dot_size))

        painter.setPen(fg)
        text_rect = QRectF(dot_x + dot_size + gap, pill.top(), max(0.0, pill.right() - pad_x - (dot_x + dot_size + gap)), pill.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, display_text)
        painter.restore()


class _DataGridDispatcherDelegate(DataGridTextDelegate):
    """Per-column delegate router dispatching to built-in or user-supplied delegates."""

    def __init__(self, grid: Any, view: TableView):
        super().__init__(view)
        self._grid = grid
        self._textDelegate = DataGridTextDelegate(view)
        self._numberDelegate = DataGridNumberDelegate(view)
        self._dateDelegate = DataGridDateDelegate(view)
        self._statusDelegate = DataGridStatusDelegate(view)
        self._connectedDelegates: Set[int] = set()
        for d in (self._textDelegate, self._numberDelegate, self._dateDelegate, self._statusDelegate):
            self._wireDelegateSignals(d)

    def _wireDelegateSignals(self, delegate: QAbstractItemDelegate):
        did = id(delegate)
        if did in self._connectedDelegates:
            return
        self._connectedDelegates.add(did)
        delegate.commitData.connect(self.commitData)
        delegate.closeEditor.connect(self.closeEditor)

    def _syncState(self, delegate: QAbstractItemDelegate):
        if isinstance(delegate, TableItemDelegate):
            delegate.hoverRow = self.hoverRow
            delegate.pressedRow = self.pressedRow
            delegate.selectedRows = self.selectedRows

    def _delegateFor(self, index: QModelIndex) -> QAbstractItemDelegate:
        if not index.isValid():
            return self._textDelegate
        spec = index.data(ColumnSpecRole)
        if isinstance(spec, DataColumn):
            custom = self._grid.columnDelegate(spec.key)
            if custom is not None:
                self._wireDelegateSignals(custom)
                return custom
            if spec.delegate is not None:
                self._wireDelegateSignals(spec.delegate)
                return spec.delegate
            if spec.columnType == DataColumnType.NUMBER:
                return self._numberDelegate
            if spec.columnType == DataColumnType.DATE:
                return self._dateDelegate
            if spec.columnType == DataColumnType.STATUS:
                return self._statusDelegate
        return self._textDelegate

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        delegate = self._delegateFor(index)
        self._syncState(delegate)
        delegate.paint(painter, option, index)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        delegate = self._delegateFor(index)
        self._syncState(delegate)
        return delegate.sizeHint(option, index)

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        delegate = self._delegateFor(index)
        return delegate.createEditor(parent, option, index)

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.setModelData(editor, model, index)

    def updateEditorGeometry(self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.updateEditorGeometry(editor, option, index)

    def editorEvent(self, event, model, option, index):
        delegate = self._delegateFor(index)
        return delegate.editorEvent(event, model, option, index)

    def helpEvent(self, event, view, option, index) -> bool:
        delegate = self._delegateFor(index)
        if hasattr(delegate, "helpEvent"):
            return delegate.helpEvent(event, view, option, index)
        return super().helpEvent(event, view, option, index)
