# coding:utf-8
"""Keyboard-controllable lite filter chip groups (exclusive/multi, filled/outlined)."""
from typing import Any, List, Optional, Sequence, Union

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIconBase
from ...common.material_surface import SurfaceRole, control_state_spec, paint_focus_ring
from ..layout.flow_layout import FlowLayout
from ._m3_utils import blendColors, paintIcon


class _LiteFilterButton(QAbstractButton):
    """Single filter chip button supporting filled and outlined styles plus focus ring."""

    def __init__(
        self,
        text: str,
        parent: Optional[QWidget] = None,
        *,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        data: Any = None,
        outlined: bool = False,
        multi: bool = False,
    ):
        super().__init__(parent)
        self._icon = icon
        self._data = data
        self._outlined = bool(outlined)
        self._multi = bool(multi)
        self._hovered = False
        self._borderRadius = 16
        self._owner: Optional["_LiteFilterBase"] = None

        self.setText("" if text is None else str(text))
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAccessibleName(self.text())
        self.setFont(getFont(designMetric("chipFontSize", widget=self, default=13)))
        designTokens.subscribe(self, self._onTokensChanged)

    def _onTokensChanged(self):
        self.setFont(getFont(designMetric("chipFontSize", widget=self, default=13)))
        self.updateGeometry()
        self.update()

    def setOwner(self, owner: "_LiteFilterBase"):
        self._owner = owner

    def itemData(self) -> Any:
        return self._data

    def setItemData(self, data: Any):
        self._data = data

    def itemIcon(self):
        return self._icon

    def setItemIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        self._icon = icon
        self.updateGeometry()
        self.update()

    def setBorderRadius(self, radius: int):
        self._borderRadius = max(0, int(radius))
        self.update()

    def isOutlined(self) -> bool:
        return self._outlined

    def setOutlined(self, outlined: bool):
        self._outlined = bool(outlined)
        self.update()

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        height = designMetric("chipHeight", widget=self, default=32)
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        pad_x = 14
        icon_w = 16 + 6 if self._icon is not None else 0
        check_w = 14 + 4 if (self._multi and self.isChecked()) else 0
        width = max(44, pad_x * 2 + icon_w + check_w + text_w)
        return QSize(width, height)

    def enterEvent(self, e):
        self._hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.update()
        super().leaveEvent(e)

    def focusInEvent(self, e):
        super().focusInEvent(e)
        if self._owner is not None:
            self._owner._setActiveFocusStop(self)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def keyPressEvent(self, e: QKeyEvent):
        if not self.isEnabled():
            e.ignore()
            return
        key = e.key()
        if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
            if self._owner is not None and self._owner._handleArrowKey(self, key):
                e.accept()
                return
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.click()
            e.accept()
            return
        super().keyPressEvent(e)

    def _paletteColors(self):
        enabled = self.isEnabled()
        selected = self.isChecked()
        spec = control_state_spec(
            self,
            SurfaceRole.CARD,
            hovered=self._hovered,
            pressed=self.isDown(),
            selected=selected,
            disabled=not enabled,
        )
        accent = spec.accent
        if not enabled:
            if self._outlined:
                bg = QColor(Qt.transparent)
                border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
            else:
                bg = semanticColor(SemanticColor.BG_DISABLED, widget=self)
                border = bg
            fg = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
            return bg, border, fg, 1.0

        if selected:
            if self._outlined:
                tint = QColor(accent)
                tint.setAlpha(46 if self.isDown() else (36 if self._hovered else 24))
                bg = tint
                border = accent
                fg = accent if not spec.highContrast else spec.foreground
                bw = 1.6 if not spec.highContrast else 2.0
                return bg, border, fg, bw
            bg = blendColors(accent, QColor(0, 0, 0, 255), 0.14 if self.isDown() else 0.0)
            if self._hovered and not self.isDown():
                bg = blendColors(accent, QColor(255, 255, 255, 255), 0.10)
            border = bg
            fg = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
            return bg, border, fg, 1.0

        # Unselected enabled
        if self._outlined:
            bg = spec.background if (self._hovered or self.isDown()) else QColor(Qt.transparent)
            if not (self._hovered or self.isDown()):
                bg.setAlpha(0)
            border = semanticColor(
                SemanticColor.BORDER_STRONG if self._hovered else SemanticColor.BORDER_SUBTLE,
                widget=self,
            )
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
            return bg, border, fg, 1.2 if spec.highContrast else 1.0

        bg = spec.background
        if not (self._hovered or self.isDown()):
            base = semanticColor(SemanticColor.BG_SUBTLE if hasattr(SemanticColor, "BG_SUBTLE") else SemanticColor.BG_ALT, widget=self)
            bg = base
        border = spec.border if spec.highContrast else QColor(Qt.transparent)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        return bg, border, fg, spec.borderWidth

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        bg, border, fg, bw = self._paletteColors()
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = min(float(self._borderRadius), rect.height() / 2.0)

        painter.setBrush(bg if bg.alpha() > 0 else Qt.NoBrush)
        painter.setPen(QPen(border, bw) if border.alpha() > 0 else Qt.NoPen)
        painter.drawRoundedRect(rect, radius, radius)

        x = rect.left() + 12.0
        cy = rect.center().y()

        # Draw compact check mark in multi-selection mode when selected
        if self._multi and self.isChecked():
            pen = QPen(fg, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawLine(int(x), int(cy), int(x + 3), int(cy + 3.5))
            painter.drawLine(int(x + 3), int(cy + 3.5), int(x + 9), int(cy - 3.5))
            x += 15.0

        if self._icon is not None:
            icon_rect = QRectF(x, cy - 7.5, 15, 15)
            paintIcon(self._icon, painter, icon_rect, color=fg, enabled=self.isEnabled())
            x += 21.0

        painter.setPen(fg)
        painter.setFont(self.font())
        text_rect = QRectF(x, rect.top(), max(0.0, rect.right() - 12.0 - x), rect.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())

        if self.hasFocus() and self.isEnabled():
            paint_focus_ring(painter, self, radius)


class _LiteFilterBase(QWidget):
    """Shared base widget for keyboard-controllable filter chip groups."""

    selectionChanged = Signal(list)

    def __init__(
        self,
        items: Optional[Sequence[Union[str, tuple]]] = None,
        parent: Optional[QWidget] = None,
        *,
        outlined: bool = False,
        multi: bool = False,
    ):
        super().__init__(parent=parent)
        self._outlined = bool(outlined)
        self._multi = bool(multi)
        self._borderRadius = 16
        self._buttons: List[_LiteFilterButton] = []

        self.flowLayout = FlowLayout(self, needAni=False)
        self.flowLayout.setContentsMargins(0, 0, 0, 0)
        self.flowLayout.setHorizontalSpacing(8)
        self.flowLayout.setVerticalSpacing(8)

        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.setFocusPolicy(Qt.NoFocus)

        if items:
            self.addItems(items)

    def isOutlined(self) -> bool:
        """Return whether items use outlined visual styling."""
        return self._outlined

    def setItemSpacing(self, horizontal: int, vertical: Optional[int] = None):
        """Set horizontal and vertical spacing between filter items."""
        self.flowLayout.setHorizontalSpacing(max(0, int(horizontal)))
        self.flowLayout.setVerticalSpacing(
            max(0, int(horizontal if vertical is None else vertical))
        )

    def setBorderRadius(self, radius: int):
        """Set corner radius in logical pixels for all filter items."""
        self._borderRadius = max(0, int(radius))
        for btn in self._buttons:
            btn.setBorderRadius(self._borderRadius)

    def borderRadius(self) -> int:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def addItem(
        self,
        text: str,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        data: Any = None,
    ) -> int:
        """Append a filter item and return its index."""
        return self.insertItem(len(self._buttons), text, icon=icon, data=data)

    def insertItem(
        self,
        index: int,
        text: str,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        data: Any = None,
    ) -> int:
        """Insert a filter item at the given index and return the actual index."""
        if index < 0 or index > len(self._buttons):
            index = len(self._buttons)

        btn = _LiteFilterButton(
            text,
            self,
            icon=icon,
            data=data,
            outlined=self._outlined,
            multi=self._multi,
        )
        btn.setBorderRadius(self._borderRadius)
        btn.setOwner(self)
        btn.clicked.connect(lambda _checked=False, b=btn: self._onButtonClicked(b))

        self._buttons.insert(index, btn)
        self._rebuildLayout()
        self._updateFocusStops()
        btn.show()
        self.updateGeometry()
        return index

    def addItems(self, items: Sequence[Union[str, tuple]]):
        """Add multiple filter items from strings or (text, data) / (text, icon, data) tuples."""
        for entry in items:
            if isinstance(entry, tuple):
                if len(entry) == 2:
                    self.addItem(entry[0], data=entry[1])
                elif len(entry) >= 3:
                    self.addItem(entry[0], icon=entry[1], data=entry[2])
                elif len(entry) == 1:
                    self.addItem(entry[0])
            else:
                self.addItem(str(entry))

    def removeItem(self, index: int):
        """Remove filter item at index."""
        if not 0 <= index < len(self._buttons):
            return
        btn = self._buttons.pop(index)
        was_selected = btn.isChecked()
        self.flowLayout.removeWidget(btn)
        btn.hide()
        btn.deleteLater()
        self._updateFocusStops()
        self.updateGeometry()
        if was_selected:
            self._emitSelectionChanged()

    def clear(self):
        """Remove all filter items."""
        had_selection = any(b.isChecked() for b in self._buttons)
        while self._buttons:
            btn = self._buttons.pop()
            self.flowLayout.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
        self._updateFocusStops()
        self.updateGeometry()
        if had_selection:
            self._emitSelectionChanged()

    def _rebuildLayout(self):
        while self.flowLayout.count():
            self.flowLayout.takeAt(0)
        for btn in self._buttons:
            self.flowLayout.addWidget(btn)

    def count(self) -> int:
        """Return total number of filter items."""
        return len(self._buttons)

    def buttonAt(self, index: int) -> Optional[QAbstractButton]:
        """Return the internal button widget at index, or None."""
        if 0 <= index < len(self._buttons):
            return self._buttons[index]
        return None

    def itemText(self, index: int) -> str:
        """Return label text for the item at index."""
        return self._buttons[index].text() if 0 <= index < len(self._buttons) else ""

    def setItemText(self, index: int, text: str):
        """Update label text for the item at index."""
        if 0 <= index < len(self._buttons):
            btn = self._buttons[index]
            btn.setText("" if text is None else str(text))
            btn.setAccessibleName(btn.text())
            btn.updateGeometry()

    def itemData(self, index: int) -> Any:
        """Return associated user data for the item at index."""
        return self._buttons[index].itemData() if 0 <= index < len(self._buttons) else None

    def setItemData(self, index: int, data: Any):
        """Update associated user data for the item at index."""
        if 0 <= index < len(self._buttons):
            self._buttons[index].setItemData(data)

    def setItemIcon(self, index: int, icon: Optional[Union[str, QIcon, FluentIconBase]]):
        """Update icon for the item at index."""
        if 0 <= index < len(self._buttons):
            self._buttons[index].setItemIcon(icon)

    def isItemEnabled(self, index: int) -> bool:
        """Return whether the item at index is enabled."""
        return self._buttons[index].isEnabled() if 0 <= index < len(self._buttons) else False

    def setItemEnabled(self, index: int, enabled: bool):
        """Enable or disable the item at index."""
        if 0 <= index < len(self._buttons):
            self._buttons[index].setEnabled(bool(enabled))
            self._updateFocusStops()

    def selectedIndexes(self) -> List[int]:
        """Return indices of currently selected items in order."""
        return [i for i, b in enumerate(self._buttons) if b.isChecked()]

    def selectedTexts(self) -> List[str]:
        """Return texts of currently selected items."""
        return [b.text() for b in self._buttons if b.isChecked()]

    def selectedData(self) -> List[Any]:
        """Return user data values of currently selected items."""
        return [b.itemData() for b in self._buttons if b.isChecked()]

    def _orderedFocusableButtons(self) -> List[_LiteFilterButton]:
        return [b for b in self._buttons if b.isEnabled() and not b.isHidden()]

    def _setActiveFocusStop(self, active: Optional[_LiteFilterButton]):
        for btn in self._buttons:
            if not btn.isEnabled():
                btn.setFocusPolicy(Qt.NoFocus)
            else:
                btn.setFocusPolicy(Qt.StrongFocus if btn is active else Qt.ClickFocus)
        if active is not None:
            self.setFocusProxy(active)
            self.setFocusPolicy(Qt.StrongFocus)
        else:
            self.setFocusProxy(None)
            self.setFocusPolicy(Qt.NoFocus)

    def _updateFocusStops(self):
        ordered = self._orderedFocusableButtons()
        if not ordered:
            self._setActiveFocusStop(None)
            return
        proxy = self.focusProxy()
        if isinstance(proxy, _LiteFilterButton) and proxy in ordered:
            self._setActiveFocusStop(proxy)
            return
        selected = next((b for b in ordered if b.isChecked()), ordered[0])
        self._setActiveFocusStop(selected)

    def _handleArrowKey(self, current: _LiteFilterButton, key: int) -> bool:
        ordered = self._orderedFocusableButtons()
        if not ordered or current not in ordered:
            return False
        idx = ordered.index(current)
        if key in (Qt.Key_Left, Qt.Key_Up):
            target = ordered[(idx - 1) % len(ordered)]
        elif key in (Qt.Key_Right, Qt.Key_Down):
            target = ordered[(idx + 1) % len(ordered)]
        elif key == Qt.Key_Home:
            target = ordered[0]
        elif key == Qt.Key_End:
            target = ordered[-1]
        else:
            return False
        self._setActiveFocusStop(target)
        target.setFocus(Qt.OtherFocusReason)
        return True

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.EnabledChange:
            self._updateFocusStops()

    def _onButtonClicked(self, button: _LiteFilterButton):
        raise NotImplementedError

    def _emitSelectionChanged(self):
        self.selectionChanged.emit(self.selectedTexts())


class ExclusiveLiteFilter(_LiteFilterBase):
    """Single-selection filled filter chip group with keyboard arrow navigation."""

    currentChanged = Signal(int)

    def __init__(
        self,
        items: Optional[Sequence[Union[str, tuple]]] = None,
        parent: Optional[QWidget] = None,
        *,
        deselectable: bool = False,
    ):
        """Initialize ExclusiveLiteFilter.

        Parameters
        ----------
        items: sequence of str or tuple, optional
            Initial filter items.
        parent: QWidget, optional
            Parent widget.
        deselectable: bool, default False
            Whether clicking the currently selected chip clears the selection.
        """
        self._deselectable = bool(deselectable)
        super().__init__(items=items, parent=parent, outlined=False, multi=False)
        self.setAccessibleName("互斥过滤器")

    def isDeselectable(self) -> bool:
        """Return whether clicking the selected item clears selection."""
        return self._deselectable

    def setDeselectable(self, deselectable: bool):
        """Set whether clicking the selected item clears selection."""
        self._deselectable = bool(deselectable)

    def currentIndex(self) -> int:
        """Return index of currently selected item, or -1 if none."""
        for i, b in enumerate(self._buttons):
            if b.isChecked():
                return i
        return -1

    def currentText(self) -> str:
        """Return text of currently selected item, or empty string."""
        idx = self.currentIndex()
        return self.itemText(idx) if idx >= 0 else ""

    def currentData(self) -> Any:
        """Return user data of currently selected item, or None."""
        idx = self.currentIndex()
        return self.itemData(idx) if idx >= 0 else None

    def setCurrentIndex(self, index: int):
        """Select item at index, or clear selection when index is -1."""
        old_idx = self.currentIndex()
        if index < 0:
            for b in self._buttons:
                b.setChecked(False)
            if old_idx != -1:
                self.currentChanged.emit(-1)
                self._emitSelectionChanged()
            self._updateFocusStops()
            return

        if not 0 <= index < len(self._buttons):
            return

        for i, b in enumerate(self._buttons):
            b.setChecked(i == index)
        self._updateFocusStops()
        if index != old_idx:
            self.currentChanged.emit(index)
            self._emitSelectionChanged()

    def setCurrentText(self, text: str) -> bool:
        """Select first item matching text. Returns True if found."""
        for i, b in enumerate(self._buttons):
            if b.text() == text:
                self.setCurrentIndex(i)
                return True
        return False

    def clearSelection(self):
        """Clear the current selection."""
        self.setCurrentIndex(-1)

    def _onButtonClicked(self, button: _LiteFilterButton):
        if button not in self._buttons or not button.isEnabled():
            return
        idx = self._buttons.index(button)
        old_idx = next((i for i, b in enumerate(self._buttons) if b is not button and b.isChecked()), -1)
        if old_idx == -1 and not button.isChecked():
            # clicked the already-selected button
            if self._deselectable:
                self.setCurrentIndex(-1)
            else:
                button.setChecked(True)
            return
        self.setCurrentIndex(idx)

    def removeItem(self, index: int):
        old_idx = self.currentIndex()
        super().removeItem(index)
        new_idx = self.currentIndex()
        if new_idx != old_idx:
            self.currentChanged.emit(new_idx)

    def clear(self):
        old_idx = self.currentIndex()
        super().clear()
        if old_idx != -1:
            self.currentChanged.emit(-1)


class MultiSelectionLiteFilter(_LiteFilterBase):
    """Multi-selection filled filter chip group with keyboard arrow navigation."""

    itemToggled = Signal(int, bool)

    def __init__(
        self,
        items: Optional[Sequence[Union[str, tuple]]] = None,
        parent: Optional[QWidget] = None,
    ):
        """Initialize MultiSelectionLiteFilter."""
        super().__init__(items=items, parent=parent, outlined=False, multi=True)
        self.setAccessibleName("多选过滤器")

    def isItemSelected(self, index: int) -> bool:
        """Return whether the item at index is selected."""
        return self._buttons[index].isChecked() if 0 <= index < len(self._buttons) else False

    def setItemSelected(self, index: int, selected: bool):
        """Set selection state of item at index."""
        if not 0 <= index < len(self._buttons):
            return
        btn = self._buttons[index]
        target = bool(selected)
        if btn.isChecked() == target:
            return
        btn.setChecked(target)
        btn.updateGeometry()
        btn.update()
        self.itemToggled.emit(index, target)
        self._emitSelectionChanged()

    def setSelectedIndexes(self, indexes: Sequence[int]):
        """Replace selected indices with the provided sequence."""
        target = {i for i in indexes if 0 <= i < len(self._buttons)}
        changed = []
        for i, btn in enumerate(self._buttons):
            want = i in target
            if btn.isChecked() != want:
                btn.setChecked(want)
                btn.updateGeometry()
                btn.update()
                changed.append((i, want))
        for i, state in changed:
            self.itemToggled.emit(i, state)
        if changed:
            self._emitSelectionChanged()

    def setSelectedTexts(self, texts: Sequence[str]):
        """Select all items whose text is in texts."""
        text_set = set(texts)
        self.setSelectedIndexes([i for i, b in enumerate(self._buttons) if b.text() in text_set])

    def selectAll(self):
        """Select all enabled filter items."""
        self.setSelectedIndexes([i for i, b in enumerate(self._buttons) if b.isEnabled()])

    def clearSelection(self):
        """Deselect all filter items."""
        self.setSelectedIndexes([])

    def _onButtonClicked(self, button: _LiteFilterButton):
        if button not in self._buttons or not button.isEnabled():
            return
        idx = self._buttons.index(button)
        button.updateGeometry()
        button.update()
        self.itemToggled.emit(idx, button.isChecked())
        self._emitSelectionChanged()


class OutlinedExclusiveLiteFilter(ExclusiveLiteFilter):
    """Outlined single-selection filter chip group with keyboard navigation."""

    def __init__(
        self,
        items: Optional[Sequence[Union[str, tuple]]] = None,
        parent: Optional[QWidget] = None,
        *,
        deselectable: bool = False,
    ):
        """Initialize OutlinedExclusiveLiteFilter."""
        super().__init__(items=None, parent=parent, deselectable=deselectable)
        self._outlined = True
        self.setAccessibleName("描边互斥过滤器")
        if items:
            self.addItems(items)


class OutlinedMultiSelectionLiteFilter(MultiSelectionLiteFilter):
    """Outlined multi-selection filter chip group with keyboard navigation."""

    def __init__(
        self,
        items: Optional[Sequence[Union[str, tuple]]] = None,
        parent: Optional[QWidget] = None,
    ):
        """Initialize OutlinedMultiSelectionLiteFilter."""
        super().__init__(items=None, parent=parent)
        self._outlined = True
        self.setAccessibleName("描边多选过滤器")
        if items:
            self.addItems(items)
