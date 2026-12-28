# coding:utf-8
"""Circle color pickers, custom dropdown color controls, and color setting cards."""

from typing import List, Optional, Sequence, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLayout,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...common.config import ColorConfigItem, qconfig
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from ...common.style_sheet import FluentStyleSheet
from ..dialog_box.circle_color_picker import CircleColorItem
from ..dialog_box.color_dialog import ColorDialog
from ..dialog_box.color_palette import ColorPalette, ColorSwatch, DropDownColorPalette
from ..dialog_box.color_picker_button import ColorButton, ColorPickerFlyoutView
from ..layout.flow_layout import FlowLayout
from ..settings.setting_card import SettingCard
from .button import TransparentToolButton
from .flyout import Flyout, FlyoutAnimationType

ColorLike = Union[QColor, str, Qt.GlobalColor]


def _normalizeColors(colors: Optional[Sequence[ColorLike]]) -> List[QColor]:
    result: List[QColor] = []
    if not colors:
        return result
    for c in colors:
        qc = QColor(c)
        if qc.isValid() and qc not in result:
            result.append(qc)
    return result


class _BaseCircleColorPicker(QWidget):
    """Shared logic for oriented and flow circle color pickers."""

    colorChanged = Signal(QColor)
    addColorClicked = Signal()
    colorRemoved = Signal(QColor)
    colorAdded = Signal(QColor)
    colorsChanged = Signal(list)

    def __init__(self, colors: Optional[Sequence[ColorLike]] = None,
                 parent: Optional[QWidget] = None,
                 showAddButton: bool = True,
                 enableColorDialog: bool = True):
        super().__init__(parent)
        self.buttonGroup = QButtonGroup(self)
        self.buttonGroup.setExclusive(True)
        self.buttonGroup.buttonClicked.connect(self._onButtonClicked)

        self._colors: List[QColor] = []
        self._showAddButton = bool(showAddButton)
        self._enableColorDialog = bool(enableColorDialog)

        self.addButton = QToolButton(self)
        self.addButton.setFixedSize(30, 30)
        self.addButton.setCursor(Qt.PointingHandCursor)
        self.addButton.setIcon(FIF.ADD.icon())
        self.addButton.setToolTip(self.tr("Add custom color"))
        self.addButton.clicked.connect(self._onAddClicked)
        self.addButton.setVisible(self._showAddButton)

        self._itemsLayout = self._createLayout()
        FluentStyleSheet.CIRCLE_COLOR_PICKER.apply(self)

        if colors:
            self.setColors(colors)
        else:
            self._appendWidget(self.addButton)

    def _createLayout(self) -> QLayout:
        raise NotImplementedError

    def _appendWidget(self, w: QWidget):
        self._itemsLayout.addWidget(w)

    def _insertBeforeAdd(self, w: QWidget):
        idx = self._itemsLayout.indexOf(self.addButton)
        if idx >= 0 and hasattr(self._itemsLayout, "insertWidget"):
            self._itemsLayout.insertWidget(idx, w)
        else:
            self._itemsLayout.addWidget(w)

    def _removeWidget(self, w: QWidget):
        self._itemsLayout.removeWidget(w)

    def _onAddClicked(self):
        self.addColorClicked.emit()
        if self._enableColorDialog and self.receivers("2addColorClicked()") == 0:
            dialog = ColorDialog(self.color() if self.color().isValid() else QColor("#009faa"),
                                 self.tr("Select Color"), self.window())
            if dialog.exec():
                self.addColor(dialog.color)
                self.setColor(dialog.color, emitSignal=True)

    def _onButtonClicked(self, button):
        if isinstance(button, CircleColorItem) and button.color.isValid():
            self.colorChanged.emit(QColor(button.color))

    def colors(self) -> List[QColor]:
        """Return a copy of the available color list."""
        return [QColor(c) for c in self._colors]

    def setColors(self, colors: Sequence[ColorLike]):
        """Replace all color swatches."""
        for btn in list(self.buttonGroup.buttons()):
            self.buttonGroup.removeButton(btn)
            self._removeWidget(btn)
            btn.setParent(None)
            btn.deleteLater()

        self._removeWidget(self.addButton)
        self._colors = []
        for c in _normalizeColors(colors):
            self._addColorItem(c, insertBeforeAdd=False, emitSignals=False)

        self._appendWidget(self.addButton)
        self.addButton.setVisible(self._showAddButton)
        self.updateGeometry()
        self.colorsChanged.emit(self.colors())

    def _addColorItem(self, color: QColor, insertBeforeAdd: bool = True,
                      emitSignals: bool = True) -> Optional[CircleColorItem]:
        qc = QColor(color)
        if not qc.isValid() or qc in self._colors:
            return None
        self._colors.append(qc)
        item = CircleColorItem(qc, self)
        item.removeRequested.connect(lambda _=False: self.removeColor(qc))
        if insertBeforeAdd:
            self._insertBeforeAdd(item)
        else:
            self._appendWidget(item)
        self.buttonGroup.addButton(item)
        if emitSignals:
            self.colorAdded.emit(QColor(qc))
            self.colorsChanged.emit(self.colors())
        return item

    def addColor(self, color: ColorLike, updateLayout: bool = True) -> Optional[CircleColorItem]:
        """Append a new color swatch if valid and not already present."""
        item = self._addColorItem(QColor(color), insertBeforeAdd=updateLayout, emitSignals=True)
        self.updateGeometry()
        return item

    def removeColor(self, color: ColorLike):
        """Remove a color swatch if present."""
        qc = QColor(color)
        if qc not in self._colors:
            return
        for btn in list(self.buttonGroup.buttons()):
            if btn.color == qc:
                self.buttonGroup.removeButton(btn)
                self._removeWidget(btn)
                btn.setParent(None)
                btn.deleteLater()
                self._colors.remove(qc)
                self.updateGeometry()
                self.colorRemoved.emit(QColor(qc))
                self.colorsChanged.emit(self.colors())
                break

    def setColor(self, color: ColorLike, emitSignal: bool = False):
        """Select the matching color swatch."""
        qc = QColor(color)
        for btn in self.buttonGroup.buttons():
            if btn.color == qc:
                if not btn.isChecked():
                    btn.setChecked(True)
                    if emitSignal:
                        self.colorChanged.emit(QColor(btn.color))
                return

    def color(self) -> QColor:
        """Return currently selected QColor (invalid QColor if none selected)."""
        btn = self.buttonGroup.checkedButton()
        return QColor(btn.color) if btn else QColor()

    def setShowAddButton(self, show: bool):
        """Show or hide the trailing add-custom-color button."""
        self._showAddButton = bool(show)
        self.addButton.setVisible(self._showAddButton)
        self.updateGeometry()

    def isAddButtonVisible(self) -> bool:
        """Return whether the add button is visible."""
        return self._showAddButton


class HorizontalCircleColorPicker(_BaseCircleColorPicker):
    """Horizontal row of circular color swatches with optional add button."""

    def __init__(self, colors: Optional[Sequence[ColorLike]] = None,
                 parent: Optional[QWidget] = None,
                 spacing: int = 10,
                 showAddButton: bool = True):
        """Initialize a HorizontalCircleColorPicker."""
        self._spacing = max(0, int(spacing))
        super().__init__(colors, parent, showAddButton=showAddButton)

    def _createLayout(self) -> QHBoxLayout:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self._spacing)
        layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        return layout

    def orientation(self) -> Qt.Orientation:
        """Return picker layout orientation (Qt.Horizontal)."""
        return Qt.Horizontal

    def setSpacing(self, spacing: int):
        """Set horizontal spacing between color items."""
        self._spacing = max(0, int(spacing))
        self._itemsLayout.setSpacing(self._spacing)


class VerticalCircleColorPicker(_BaseCircleColorPicker):
    """Vertical column of circular color swatches with optional add button."""

    def __init__(self, colors: Optional[Sequence[ColorLike]] = None,
                 parent: Optional[QWidget] = None,
                 spacing: int = 10,
                 showAddButton: bool = True):
        """Initialize a VerticalCircleColorPicker."""
        self._spacing = max(0, int(spacing))
        super().__init__(colors, parent, showAddButton=showAddButton)

    def _createLayout(self) -> QVBoxLayout:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self._spacing)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        return layout

    def orientation(self) -> Qt.Orientation:
        """Return picker layout orientation (Qt.Vertical)."""
        return Qt.Vertical

    def setSpacing(self, spacing: int):
        """Set vertical spacing between color items."""
        self._spacing = max(0, int(spacing))
        self._itemsLayout.setSpacing(self._spacing)


class FlowCircleColorPicker(_BaseCircleColorPicker):
    """Wrapping flow-layout circular color picker that adapts to container width."""

    def __init__(self, colors: Optional[Sequence[ColorLike]] = None,
                 parent: Optional[QWidget] = None,
                 horizontalSpacing: int = 10,
                 verticalSpacing: int = 10,
                 showAddButton: bool = True):
        """Initialize a FlowCircleColorPicker."""
        self._hSpacing = max(0, int(horizontalSpacing))
        self._vSpacing = max(0, int(verticalSpacing))
        super().__init__(colors, parent, showAddButton=showAddButton)

    def _createLayout(self) -> FlowLayout:
        layout = FlowLayout(self, needAni=False)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(self._hSpacing)
        layout.setVerticalSpacing(self._vSpacing)
        return layout

    def setHorizontalSpacing(self, spacing: int):
        """Set horizontal spacing between wrapped swatches."""
        self._hSpacing = max(0, int(spacing))
        self._itemsLayout.setHorizontalSpacing(self._hSpacing)
        self.updateGeometry()

    def setVerticalSpacing(self, spacing: int):
        """Set vertical spacing between wrapped rows."""
        self._vSpacing = max(0, int(spacing))
        self._itemsLayout.setVerticalSpacing(self._vSpacing)
        self.updateGeometry()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._itemsLayout.heightForWidth(width)


class CustomDropDownColorPalette(DropDownColorPalette):
    """Drop-down color palette button with configurable standard/custom swatches."""

    colorChanged = Signal(QColor)
    customColorsUpdated = Signal(list)

    def __init__(self, icon: Union[str, QIcon, FIF] = FIF.PALETTE,
                 parent: Optional[QWidget] = None,
                 color: ColorLike = "#009faa",
                 paletteColors: Optional[Sequence[ColorLike]] = None,
                 customColors: Optional[Sequence[ColorLike]] = None,
                 enableAlpha: bool = False):
        """Initialize a CustomDropDownColorPalette.

        Parameters
        ----------
        icon: str | QIcon | FluentIcon
            Button icon.
        parent: QWidget, optional
            Parent widget.
        color: QColor | str | Qt.GlobalColor
            Initial selected color.
        paletteColors: sequence, optional
            Optional custom standard swatch colors overriding defaults.
        customColors: sequence, optional
            Initial recent/custom color list.
        enableAlpha: bool
            Enable alpha selection in the custom color dialog.
        """
        super().__init__(icon, parent)
        self.currentColor = QColor(color) if QColor(color).isValid() else QColor(Qt.black)
        self._paletteColors: List[QColor] = _normalizeColors(paletteColors)
        self.customColors = _normalizeColors(customColors)
        self._enableAlpha = bool(enableAlpha)

    def color(self) -> QColor:
        """Return currently selected color."""
        return QColor(self.currentColor)

    def setColor(self, color: ColorLike, emitSignal: bool = True):
        """Set current color and optionally emit selection signals."""
        qc = QColor(color)
        if not qc.isValid():
            return
        changed = qc != self.currentColor
        self.currentColor = qc
        self.update()
        if changed and emitSignal:
            self.colorSelected.emit(QColor(qc))
            self.colorChanged.emit(QColor(qc))

    def paletteColors(self) -> List[QColor]:
        """Return configured custom standard palette colors."""
        return [QColor(c) for c in self._paletteColors]

    def setPaletteColors(self, colors: Sequence[ColorLike]):
        """Set custom standard swatch colors displayed in the flyout palette."""
        self._paletteColors = _normalizeColors(colors)

    def setCustomColors(self, colors: Sequence[ColorLike]):
        """Set persistent custom/recent color list."""
        self.customColors = _normalizeColors(colors)
        self.customColorsUpdated.emit([QColor(c) for c in self.customColors])

    def addCustomColor(self, color: ColorLike):
        """Append a color to the custom color list if valid and unique."""
        qc = QColor(color)
        if qc.isValid() and qc not in self.customColors:
            self.customColors.append(qc)
            self.customColorsUpdated.emit([QColor(c) for c in self.customColors])

    def setEnableAlpha(self, enable: bool):
        """Enable or disable alpha channel in the color dialog."""
        self._enableAlpha = bool(enable)

    def createPaletteView(self, parent: Optional[QWidget] = None) -> ColorPalette:
        """Build a configured ColorPalette instance for flyout display."""
        palette = ColorPalette(self.customColors, parent or self.window())
        palette.setAutoColor(self.currentColor)

        if self._paletteColors:
            # Replace standard row swatches with custom palette colors
            while palette.standardLayout.count():
                item = palette.standardLayout.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
            for c in self._paletteColors:
                swatch = ColorSwatch(c, palette)
                swatch.colorChanged.connect(palette.colorSelected)
                palette.standardLayout.addWidget(swatch)
            palette.standardLayout.addStretch(1)

        palette.colorSelected.connect(self._onColorSelected)
        palette.customColorsChanged.connect(self._onCustomColorsChanged)

        palette.circleColorPicker.addColorClicked.disconnect(palette._onAddCustomColorClicked)
        palette.circleColorPicker.addColorClicked.connect(self._openCustomColorDialog)

        palette.moreButton.clicked.disconnect(palette._onMoreColorsClicked)
        palette.moreButton.clicked.connect(self._openMoreColorsDialog)
        return palette

    def showFlyout(self):
        palette = self.createPaletteView(self.window())
        w = Flyout.make(palette, self, self.window(), FlyoutAnimationType.PULL_UP, True)
        palette.colorSelected.connect(lambda _c: w.close())

    def _openCustomColorDialog(self):
        dialog = ColorDialog(self.currentColor, self.tr("Select Color"),
                             self.window(), enableAlpha=self._enableAlpha)
        dialog.colorChanged.connect(self._onCustomColorAdded)
        dialog.exec()

    def _openMoreColorsDialog(self):
        dialog = ColorDialog(self.currentColor, self.tr("Select Color"),
                             self.window(), enableAlpha=self._enableAlpha)
        dialog.colorChanged.connect(self._onColorSelected)
        dialog.exec()

    def _onColorSelected(self, color):
        qc = QColor(color)
        if not qc.isValid():
            return
        self.currentColor = qc
        self.colorSelected.emit(QColor(qc))
        self.colorChanged.emit(QColor(qc))
        self.update()

    def _onCustomColorsChanged(self, colors):
        self.customColors = _normalizeColors(colors)
        self.customColorsUpdated.emit([QColor(c) for c in self.customColors])


class CustomDropDownColorPicker(ColorButton):
    """Drop-down color picker button opening an HSV/RGB picker flyout with custom options."""

    customColorsUpdated = Signal(list)

    def __init__(self, color: ColorLike = "#009faa", title: str = "",
                 parent: Optional[QWidget] = None,
                 icon: Union[str, QIcon, FIF, None] = None,
                 showPreview: bool = True,
                 customColors: Optional[Sequence[ColorLike]] = None,
                 enableAlpha: bool = True):
        """Initialize a CustomDropDownColorPicker button."""
        super().__init__(color, title, parent, icon, showPreview,
                         _normalizeColors(customColors))
        self._enableAlpha = bool(enableAlpha)

    def setColor(self, color: ColorLike, emitSignal: bool = True):
        """Set selected color without emitting duplicate signals."""
        qc = QColor(color)
        if not qc.isValid():
            return
        changed = qc != self._color
        self._color = qc
        self.update()
        if changed and emitSignal:
            self.colorChanged.emit(QColor(qc))

    def setEnableAlpha(self, enable: bool):
        """Enable or disable alpha channel selection in the flyout picker."""
        self._enableAlpha = bool(enable)

    def isEnableAlpha(self) -> bool:
        """Return whether alpha channel selection is enabled."""
        return self._enableAlpha

    def setCustomColors(self, colors: Sequence[ColorLike]):
        """Replace saved custom colors."""
        self.customColors = _normalizeColors(colors)
        self.customColorsUpdated.emit([QColor(c) for c in self.customColors])

    def addCustomColor(self, color: ColorLike):
        """Add a custom color if valid and unique."""
        qc = QColor(color)
        if qc.isValid() and qc not in self.customColors:
            self.customColors.append(qc)
            self.customColorsUpdated.emit([QColor(c) for c in self.customColors])

    def createPickerView(self, parent: Optional[QWidget] = None) -> ColorPickerFlyoutView:
        """Create the flyout color picker view bound to this button."""
        view = ColorPickerFlyoutView(
            self._color, self.tr("Select Color"), parent or self.window(),
            enableAlpha=self._enableAlpha
        )
        view.colorChanged.connect(lambda c: self.setColor(c, emitSignal=True))
        return view

    def showFlyout(self):
        view = self.createPickerView(self.window())
        Flyout.make(view, self, self.window(), FlyoutAnimationType.PULL_UP, True)


class ColorPaletteSettingCard(SettingCard):
    """Setting card with a DropDownColorPalette bound bidirectionally to a ColorConfigItem."""

    colorChanged = Signal(QColor)

    def __init__(self, configItem: ColorConfigItem,
                 icon: Union[str, QIcon, FluentIconBase],
                 title: str, content: Optional[str] = None,
                 parent: Optional[QWidget] = None):
        """Initialize a ColorPaletteSettingCard."""
        super().__init__(icon, title, content, parent)
        self.configItem = configItem
        self._syncing = False
        self.colorPalette = self._createPaletteButton()

        self.hBoxLayout.addWidget(self.colorPalette, 0, Qt.AlignRight)
        self.hBoxLayout.addSpacing(16)

        if configItem is not None:
            self.setValue(qconfig.get(configItem))
            configItem.valueChanged.connect(self._onConfigChanged)
            self.destroyed.connect(self._disconnectConfig)

        self.colorPalette.colorSelected.connect(self._onColorPicked)

    def _createPaletteButton(self) -> DropDownColorPalette:
        btn = DropDownColorPalette(FIF.PALETTE, self)
        btn.setFixedSize(40, 34)
        return btn

    def _disconnectConfig(self, _obj=None):
        if self.configItem is not None:
            try:
                self.configItem.valueChanged.disconnect(self._onConfigChanged)
            except (RuntimeError, TypeError):
                pass

    def _onConfigChanged(self, color):
        self._applyColor(color, updateConfig=False, emitSignal=True)

    def _onColorPicked(self, color):
        self._applyColor(color, updateConfig=True, emitSignal=True)

    def _applyColor(self, color: ColorLike, updateConfig: bool, emitSignal: bool):
        if self._syncing:
            return
        qc = QColor(color)
        if not qc.isValid():
            return
        self._syncing = True
        try:
            self.colorPalette.currentColor = qc
            self.colorPalette.update()
            if updateConfig and self.configItem is not None:
                qconfig.set(self.configItem, qc)
        finally:
            self._syncing = False
        if emitSignal:
            self.colorChanged.emit(QColor(qc))

    def color(self) -> QColor:
        """Return currently bound color."""
        return QColor(self.colorPalette.currentColor)

    def setValue(self, color: ColorLike):
        """Set card color and propagate to bound ColorConfigItem."""
        self._applyColor(color, updateConfig=True, emitSignal=False)


class ColorPickerSettingCard(SettingCard):
    """Setting card with a drop-down color picker button bound bidirectionally to a ColorConfigItem."""

    colorChanged = Signal(QColor)

    def __init__(self, configItem: ColorConfigItem,
                 icon: Union[str, QIcon, FluentIconBase],
                 title: str, content: Optional[str] = None,
                 parent: Optional[QWidget] = None,
                 enableAlpha: bool = False):
        """Initialize a ColorPickerSettingCard."""
        super().__init__(icon, title, content, parent)
        self.configItem = configItem
        self._enableAlpha = bool(enableAlpha)
        self._syncing = False
        self.colorButton = self._createPickerButton()

        self.hBoxLayout.addWidget(self.colorButton, 0, Qt.AlignRight)
        self.hBoxLayout.addSpacing(16)

        if configItem is not None:
            self.setValue(qconfig.get(configItem))
            configItem.valueChanged.connect(self._onConfigChanged)
            self.destroyed.connect(self._disconnectConfig)

        self.colorButton.colorChanged.connect(self._onColorPicked)

    def _createPickerButton(self) -> CustomDropDownColorPicker:
        initial = qconfig.get(self.configItem) if self.configItem is not None else QColor("#009faa")
        btn = CustomDropDownColorPicker(
            initial, self.tr("Color"), self, showPreview=True,
            enableAlpha=self._enableAlpha
        )
        btn.setFixedSize(112, 34)
        return btn

    def _disconnectConfig(self, _obj=None):
        if self.configItem is not None:
            try:
                self.configItem.valueChanged.disconnect(self._onConfigChanged)
            except (RuntimeError, TypeError):
                pass

    def _onConfigChanged(self, color):
        self._applyColor(color, updateConfig=False, emitSignal=True)

    def _onColorPicked(self, color):
        self._applyColor(color, updateConfig=True, emitSignal=True)

    def _applyColor(self, color: ColorLike, updateConfig: bool, emitSignal: bool):
        if self._syncing:
            return
        qc = QColor(color)
        if not qc.isValid():
            return
        self._syncing = True
        try:
            self.colorButton.setColor(qc, emitSignal=False)
            if updateConfig and self.configItem is not None:
                qconfig.set(self.configItem, qc)
        finally:
            self._syncing = False
        if emitSignal:
            self.colorChanged.emit(QColor(qc))

    def color(self) -> QColor:
        """Return currently bound color."""
        return QColor(self.colorButton.color())

    def setValue(self, color: ColorLike):
        """Set card color and propagate to bound ColorConfigItem."""
        self._applyColor(color, updateConfig=True, emitSignal=False)


class CustomColorPaletteSettingCard(ColorPaletteSettingCard):
    """Setting card using CustomDropDownColorPalette with preset swatches and reset."""

    def __init__(self, configItem: ColorConfigItem,
                 icon: Union[str, QIcon, FluentIconBase],
                 title: str, content: Optional[str] = None,
                 paletteColors: Optional[Sequence[ColorLike]] = None,
                 customColors: Optional[Sequence[ColorLike]] = None,
                 enableAlpha: bool = False,
                 showResetButton: bool = True,
                 parent: Optional[QWidget] = None):
        """Initialize a CustomColorPaletteSettingCard."""
        self._paletteColors = _normalizeColors(paletteColors)
        self._customColors = _normalizeColors(customColors)
        self._enableAlpha = bool(enableAlpha)
        super().__init__(configItem, icon, title, content, parent)

        self.resetButton = TransparentToolButton(FIF.SYNC, self)
        self.resetButton.setFixedSize(30, 30)
        self.resetButton.setToolTip(self.tr("Reset to default"))
        self.resetButton.clicked.connect(self.resetToDefault)
        self.resetButton.setVisible(bool(showResetButton))
        idx = self.hBoxLayout.indexOf(self.colorPalette)
        if idx >= 0:
            self.hBoxLayout.insertWidget(idx, self.resetButton, 0, Qt.AlignRight)
            self.hBoxLayout.insertSpacing(idx + 1, 6)

    def _createPaletteButton(self) -> CustomDropDownColorPalette:
        initial = qconfig.get(self.configItem) if self.configItem is not None else QColor("#009faa")
        btn = CustomDropDownColorPalette(
            FIF.PALETTE, self, color=initial,
            paletteColors=self._paletteColors,
            customColors=self._customColors,
            enableAlpha=self._enableAlpha,
        )
        btn.setFixedSize(40, 34)
        return btn

    def setPaletteColors(self, colors: Sequence[ColorLike]):
        """Update preset standard swatch colors."""
        self._paletteColors = _normalizeColors(colors)
        self.colorPalette.setPaletteColors(self._paletteColors)

    def setCustomColors(self, colors: Sequence[ColorLike]):
        """Update saved custom colors."""
        self._customColors = _normalizeColors(colors)
        self.colorPalette.setCustomColors(self._customColors)

    def resetToDefault(self):
        """Reset bound color back to configItem default value."""
        if self.configItem is not None:
            self._applyColor(self.configItem.defaultValue, updateConfig=True, emitSignal=True)


class CustomColorPickerSettingCard(ColorPickerSettingCard):
    """Setting card using CustomDropDownColorPicker with custom presets, alpha, and reset."""

    def __init__(self, configItem: ColorConfigItem,
                 icon: Union[str, QIcon, FluentIconBase],
                 title: str, content: Optional[str] = None,
                 customColors: Optional[Sequence[ColorLike]] = None,
                 enableAlpha: bool = True,
                 showResetButton: bool = True,
                 parent: Optional[QWidget] = None):
        """Initialize a CustomColorPickerSettingCard."""
        self._customColors = _normalizeColors(customColors)
        super().__init__(configItem, icon, title, content, parent, enableAlpha=enableAlpha)

        self.resetButton = TransparentToolButton(FIF.SYNC, self)
        self.resetButton.setFixedSize(30, 30)
        self.resetButton.setToolTip(self.tr("Reset to default"))
        self.resetButton.clicked.connect(self.resetToDefault)
        self.resetButton.setVisible(bool(showResetButton))
        idx = self.hBoxLayout.indexOf(self.colorButton)
        if idx >= 0:
            self.hBoxLayout.insertWidget(idx, self.resetButton, 0, Qt.AlignRight)
            self.hBoxLayout.insertSpacing(idx + 1, 6)

    def _createPickerButton(self) -> CustomDropDownColorPicker:
        initial = qconfig.get(self.configItem) if self.configItem is not None else QColor("#009faa")
        btn = CustomDropDownColorPicker(
            initial, self.tr("Color"), self, showPreview=True,
            customColors=self._customColors,
            enableAlpha=self._enableAlpha,
        )
        btn.setFixedSize(112, 34)
        return btn

    def setCustomColors(self, colors: Sequence[ColorLike]):
        """Update saved custom colors."""
        self._customColors = _normalizeColors(colors)
        self.colorButton.setCustomColors(self._customColors)

    def resetToDefault(self):
        """Reset bound color back to configItem default value."""
        if self.configItem is not None:
            self._applyColor(self.configItem.defaultValue, updateConfig=True, emitSignal=True)
