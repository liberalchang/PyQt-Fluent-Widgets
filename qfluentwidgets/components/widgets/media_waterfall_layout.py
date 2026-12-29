# coding:utf-8
"""Shortest-column waterfall (masonry) layout for variable-height widgets."""
from typing import List, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtWidgets import QLayout, QLayoutItem, QWidget, QWidgetItem


class WaterfallLayout(QLayout):
    """Masonry layout that always places the next item in the shortest column."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        column_width: int = 200,
        column_count: int = 0,
        horizontal_spacing: int = 12,
        vertical_spacing: int = 12,
        need_ani: bool = False,
        is_tight: bool = True,
    ):
        """Initialize a WaterfallLayout.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        column_width: int
            Target logical width per column when `column_count == 0`.
        column_count: int
            Explicit fixed column count. If 0, computed from available width and `column_width`.
        horizontal_spacing: int
            Logical horizontal gap between columns.
        vertical_spacing: int
            Logical vertical gap between items in the same column.
        need_ani: bool
            Whether geometry changes animate smoothly.
        is_tight: bool
            If True, hidden widgets are skipped without leaving gaps.
        """
        super().__init__(parent)
        self._items: List[QLayoutItem] = []
        self._anis: List[QPropertyAnimation] = []
        self._aniGroup = QParallelAnimationGroup(self)

        self._columnWidth = max(1, int(column_width))
        self._columnCount = max(0, int(column_count))
        self._minColumnCount = 1
        self._maxColumnCount = 0
        self._horizontalSpacing = max(0, int(horizontal_spacing))
        self._verticalSpacing = max(0, int(vertical_spacing))
        self._stretchColumns = True
        self._needAni = bool(need_ani)
        self._isTight = bool(is_tight)
        self._aniDuration = 220
        self._aniEase = QEasingCurve.OutCubic
        self._lastColumnHeights: List[int] = []

    # --- Properties ---

    def columnWidth(self) -> int:
        """Return target logical column width for auto-column mode."""
        return self._columnWidth

    def setColumnWidth(self, width: int):
        """Set target logical column width for auto-column mode."""
        width = max(1, int(width))
        if width != self._columnWidth:
            self._columnWidth = width
            self.invalidate()

    def columnCount(self) -> int:
        """Return configured fixed column count (0 means auto-fit)."""
        return self._columnCount

    def setColumnCount(self, count: int):
        """Set fixed column count (0 enables automatic column count based on width)."""
        count = max(0, int(count))
        if count != self._columnCount:
            self._columnCount = count
            self.invalidate()

    def minColumnCount(self) -> int:
        """Return minimum number of columns."""
        return self._minColumnCount

    def setMinColumnCount(self, count: int):
        """Set minimum number of columns (at least 1)."""
        count = max(1, int(count))
        if count != self._minColumnCount:
            self._minColumnCount = count
            self.invalidate()

    def maxColumnCount(self) -> int:
        """Return maximum number of columns (0 means unlimited)."""
        return self._maxColumnCount

    def setMaxColumnCount(self, count: int):
        """Set maximum number of columns (0 means unlimited)."""
        count = max(0, int(count))
        if count != self._maxColumnCount:
            self._maxColumnCount = count
            self.invalidate()

    def horizontalSpacing(self) -> int:
        """Return horizontal spacing between columns in logical pixels."""
        return self._horizontalSpacing

    def setHorizontalSpacing(self, spacing: int):
        """Set horizontal spacing between columns in logical pixels."""
        spacing = max(0, int(spacing))
        if spacing != self._horizontalSpacing:
            self._horizontalSpacing = spacing
            self.invalidate()

    def verticalSpacing(self) -> int:
        """Return vertical spacing between items in a column in logical pixels."""
        return self._verticalSpacing

    def setVerticalSpacing(self, spacing: int):
        """Set vertical spacing between items in a column in logical pixels."""
        spacing = max(0, int(spacing))
        if spacing != self._verticalSpacing:
            self._verticalSpacing = spacing
            self.invalidate()

    def isStretchColumns(self) -> bool:
        """Return whether columns expand equally to fill available width."""
        return self._stretchColumns

    def setStretchColumns(self, stretch: bool):
        """Enable or disable stretching columns to fill available width."""
        stretch = bool(stretch)
        if stretch != self._stretchColumns:
            self._stretchColumns = stretch
            self.invalidate()

    def isTight(self) -> bool:
        """Return whether hidden widgets are excluded from layout calculations."""
        return self._isTight

    def setTight(self, tight: bool):
        """Control whether hidden widgets are excluded from layout calculations."""
        tight = bool(tight)
        if tight != self._isTight:
            self._isTight = tight
            self.invalidate()

    def setAnimation(self, duration: int, ease: QEasingCurve.Type = QEasingCurve.OutCubic):
        """Configure animation duration (ms) and easing curve."""
        self._aniDuration = max(0, int(duration))
        self._aniEase = ease
        for ani in self._anis:
            ani.setDuration(self._aniDuration)
            ani.setEasingCurve(self._aniEase)

    def isAnimationEnabled(self) -> bool:
        """Return whether animated reflow is enabled."""
        return self._needAni

    def setAnimationEnabled(self, enabled: bool):
        """Enable or disable animated reflow."""
        self._needAni = bool(enabled)
        if self._needAni:
            for index, item in enumerate(self._items):
                widget = item.widget()
                if widget is not None and widget.property("waterfallAni") is None:
                    self._attachAnimation(widget, index)
        else:
            self._aniGroup.stop()
        self.invalidate()

    def effectiveColumnCount(self, available_width: int) -> int:
        """Compute the active column count for a given inner width."""
        if self._columnCount > 0:
            cols = self._columnCount
        else:
            w = max(1, int(available_width))
            gap = self._horizontalSpacing
            cols = max(1, (w + gap) // (self._columnWidth + gap))
        cols = max(self._minColumnCount, cols)
        if self._maxColumnCount > 0:
            cols = min(self._maxColumnCount, cols)
        return cols

    def columnHeights(self) -> List[int]:
        """Return the column heights (excluding outer margins) from the last layout pass."""
        return list(self._lastColumnHeights)

    # --- QLayout API ---

    def addItem(self, item: QLayoutItem):
        self._items.append(item)
        if item.widget() is not None and self._needAni:
            self._attachAnimation(item.widget(), len(self._items) - 1)

    def addWidget(self, w: QWidget):
        super().addWidget(w)

    def insertWidget(self, index: int, w: QWidget):
        """Insert a widget at the specified logical index."""
        idx = max(0, min(index, len(self._items)))
        self.addChildWidget(w)
        item = QWidgetItem(w)
        self._items.insert(idx, item)
        if self._needAni:
            self._attachAnimation(w, idx)
        self.invalidate()

    def _attachAnimation(self, widget: QWidget, index: int):
        ani = QPropertyAnimation(widget, b"geometry", self)
        ani.setDuration(self._aniDuration)
        ani.setEasingCurve(self._aniEase)
        ani.setEndValue(widget.geometry())
        widget.setProperty("waterfallAni", ani)
        self._aniGroup.addAnimation(ani)
        if index >= len(self._anis):
            self._anis.append(ani)
        else:
            self._anis.insert(index, ani)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            w = item.widget()
            if w is not None:
                ani = w.property("waterfallAni")
                if ani is not None and ani in self._anis:
                    w.setProperty("waterfallAni", None)
                    self._anis.remove(ani)
                    self._aniGroup.removeAnimation(ani)
                    ani.deleteLater()
            self.invalidate()
            return item
        return None

    def removeWidget(self, widget: QWidget):
        """Remove a widget from the layout without deleting it."""
        for i, item in enumerate(self._items):
            if item.widget() is widget:
                self.takeAt(i)
                return

    def removeAllWidgets(self):
        """Remove all items from the layout without deleting their widgets."""
        while self._items:
            self.takeAt(0)

    def takeAllWidgets(self):
        """Remove all items from the layout and schedule widget deletion."""
        while self._items:
            item = self.takeAt(0)
            if item and item.widget() is not None:
                item.widget().deleteLater()

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._doLayout(QRect(0, 0, max(0, width), 0), move=False)

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        self._doLayout(rect, move=True)

    def sizeHint(self) -> QSize:
        m = self.contentsMargins()
        avail = max(self._columnWidth, self.geometry().width() - m.left() - m.right())
        h = self.heightForWidth(avail + m.left() + m.right())
        return QSize(self._columnWidth + m.left() + m.right(), h)

    def minimumSize(self) -> QSize:
        m = self.contentsMargins()
        min_w = self._columnWidth
        min_h = 0
        for item in self._items:
            sz = item.minimumSize()
            min_w = max(min_w, sz.width()) if self._columnCount == 0 else min_w
            min_h = max(min_h, sz.height())
        if self._columnCount > 0:
            min_w = self._columnCount * 40 + (self._columnCount - 1) * self._horizontalSpacing
        return QSize(min_w + m.left() + m.right(), min_h + m.top() + m.bottom())

    # --- Core shortest-column placement ---

    def _itemHeightForWidth(self, item: QLayoutItem, width: int) -> int:
        widget = item.widget()
        if not self._isTight and widget is not None and widget.isHidden():
            if widget.hasHeightForWidth():
                return max(0, widget.heightForWidth(width))
            w_hint = widget.sizeHint()
            if w_hint.isValid():
                return max(0, w_hint.height())
            return max(0, widget.minimumSize().height())
        if item.hasHeightForWidth():
            return max(0, item.heightForWidth(width))
        hint = item.sizeHint()
        if hint.isValid():
            return max(0, hint.height())
        min_sz = item.minimumSize()
        return max(0, min_sz.height())

    def _doLayout(self, rect: QRect, move: bool) -> int:
        margin = self.contentsMargins()
        inner_x = rect.x() + margin.left()
        inner_y = rect.y() + margin.top()
        avail_w = max(0, rect.width() - margin.left() - margin.right())

        cols = self.effectiveColumnCount(avail_w)
        gap_x = self._horizontalSpacing
        gap_y = self._verticalSpacing

        total_gap = (cols - 1) * gap_x
        if self._stretchColumns and avail_w > 0:
            col_w = max(1, (avail_w - total_gap) // cols)
        else:
            col_w = self._columnWidth

        col_heights = [0] * cols
        ani_needed = False

        for item in self._items:
            widget = item.widget()
            if widget is not None and self._isTight and widget.isHidden():
                continue

            # Always choose the shortest column (earliest column on ties)
            col_idx = 0
            min_h = col_heights[0]
            for c in range(1, cols):
                if col_heights[c] < min_h:
                    min_h = col_heights[c]
                    col_idx = c

            x = inner_x + col_idx * (col_w + gap_x)
            y = inner_y + min_h
            h = self._itemHeightForWidth(item, col_w)

            if move:
                target = QRect(QPoint(x, y), QSize(col_w, h))
                ani = widget.property("waterfallAni") if widget is not None else None
                if self._needAni and ani is not None and widget.isVisible():
                    if ani.endValue() != target:
                        ani.stop()
                        ani.setStartValue(widget.geometry())
                        ani.setEndValue(target)
                        ani_needed = True
                else:
                    item.setGeometry(target)

            col_heights[col_idx] = min_h + h + gap_y

        # Trim trailing vertical spacing from populated columns
        trimmed = [max(0, ch - gap_y) if ch > 0 else 0 for ch in col_heights]
        if move:
            self._lastColumnHeights = trimmed
            if self._needAni and ani_needed:
                self._aniGroup.stop()
                self._aniGroup.start()

        total_h = max(trimmed) if trimmed else 0
        return total_h + margin.top() + margin.bottom()
