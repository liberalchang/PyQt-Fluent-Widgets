# coding:utf-8
"""Setting cards for multi-selection combo boxes and keyboard shortcuts.

Provides:
- ``MultiSelectionComboBoxSettingCard``: bidirectionally bound to a list ``ConfigItem``.
- ``ShortcutSettingCard``: bidirectionally bound to a shortcut string ``ConfigItem``.
"""
from typing import Iterable, List, Optional, Sequence, Union

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QKeySequence
from PySide6.QtWidgets import QWidget

from ...common.config import ConfigItem, qconfig
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from ..settings.setting_card import SettingCard
from .button import TransparentToolButton
from .inputs_combos import MultiSelectionComboBox
from .inputs_shortcuts import ShortcutPicker


class MultiSelectionComboBoxSettingCard(SettingCard):
    """Setting card hosting a ``MultiSelectionComboBox`` with bidirectional config binding.

    Signals
    -------
    selectionChanged(list)
        Emitted with the list of selected option values whenever the selection changes.
    """

    selectionChanged = Signal(list)

    def __init__(
        self,
        configItem: ConfigItem,
        icon: Union[str, QIcon, FluentIconBase],
        title: str,
        content: Optional[str] = None,
        texts: Optional[Sequence[str]] = None,
        options: Optional[Sequence] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(icon, title, content, parent)
        self.configItem = configItem
        self._syncing = False
        self.comboBox = MultiSelectionComboBox(self)
        self.comboBox.setMinimumWidth(200)
        self.hBoxLayout.addWidget(self.comboBox, 0, Qt.AlignmentFlag.AlignRight)
        self.hBoxLayout.addSpacing(16)

        resolved_options = list(options) if options is not None else list(getattr(configItem, "options", []))
        resolved_texts = list(texts) if texts is not None else [str(o) for o in resolved_options]
        if not resolved_options and resolved_texts:
            resolved_options = list(resolved_texts)

        self.optionToText = {opt: txt for opt, txt in zip(resolved_options, resolved_texts)}
        self.textToOption = {txt: opt for opt, txt in zip(resolved_options, resolved_texts)}

        for txt, opt in zip(resolved_texts, resolved_options):
            self.comboBox.addItem(txt, userData=opt)

        self.setValue(qconfig.get(configItem))
        self.comboBox.selectionChanged.connect(self._onComboSelectionChanged)
        configItem.valueChanged.connect(self._onConfigValueChanged)

    def value(self) -> List:
        """Return the list of currently selected option values."""
        return self.comboBox.selectedData()

    def setValue(self, values: Iterable):
        """Update both the combo box selection and the bound ``ConfigItem``."""
        target = list(values) if values is not None else []
        if self._syncing:
            return
        self._syncing = True
        try:
            self.comboBox.setSelectedData(target)
            synced = self.comboBox.selectedData()
            qconfig.set(self.configItem, synced)
        finally:
            self._syncing = False

    def _onComboSelectionChanged(self):
        if self._syncing:
            return
        selected = self.comboBox.selectedData()
        self._syncing = True
        try:
            qconfig.set(self.configItem, list(selected))
        finally:
            self._syncing = False
        self.selectionChanged.emit(list(selected))

    def _onConfigValueChanged(self, values):
        if self._syncing:
            return
        target = list(values) if values is not None else []
        self._syncing = True
        try:
            self.comboBox.setSelectedData(target)
        finally:
            self._syncing = False
        self.selectionChanged.emit(self.comboBox.selectedData())


class ShortcutSettingCard(SettingCard):
    """Setting card hosting a ``ShortcutPicker`` with bidirectional config binding.

    Signals
    -------
    shortcutChanged(str)
        Emitted whenever the assigned shortcut changes.
    """

    shortcutChanged = Signal(str)

    def __init__(
        self,
        configItem: ConfigItem,
        icon: Union[str, QIcon, FluentIconBase],
        title: str,
        content: Optional[str] = None,
        defaultShortcut: Optional[Union[str, QKeySequence]] = None,
        parent: Optional[QWidget] = None,
        *,
        requireModifier: bool = False,
    ):
        super().__init__(icon, title, content, parent)
        self.configItem = configItem
        self._syncing = False
        self._defaultShortcut = (
            QKeySequence(defaultShortcut).toString(QKeySequence.SequenceFormat.PortableText)
            if defaultShortcut is not None
            else str(getattr(configItem, "defaultValue", "") or "")
        )

        self.shortcutPicker = ShortcutPicker(
            qconfig.get(configItem) or "",
            self,
            requireModifier=requireModifier,
        )
        self.shortcutPicker.setMinimumWidth(190)

        self.resetButton = TransparentToolButton(FIF.SYNC, self)
        self.resetButton.setFixedSize(30, 30)
        self.resetButton.setIconSize(QSize(13, 13))
        self.resetButton.setToolTip(self.tr("Reset to default"))

        self.hBoxLayout.addWidget(self.shortcutPicker, 0, Qt.AlignmentFlag.AlignRight)
        self.hBoxLayout.addSpacing(4)
        self.hBoxLayout.addWidget(self.resetButton, 0, Qt.AlignmentFlag.AlignRight)
        self.hBoxLayout.addSpacing(16)

        self.shortcutPicker.shortcutChanged.connect(self._onPickerChanged)
        self.resetButton.clicked.connect(self.resetToDefault)
        configItem.valueChanged.connect(self._onConfigValueChanged)

    def value(self) -> str:
        """Return the currently configured shortcut string."""
        return self.shortcutPicker.shortcut()

    def setValue(self, shortcut: Union[str, QKeySequence]):
        """Update both the picker and the bound ``ConfigItem``."""
        text = shortcut.toString(QKeySequence.SequenceFormat.PortableText) if isinstance(shortcut, QKeySequence) else str(shortcut or "")
        if self._syncing:
            return
        self._syncing = True
        try:
            self.shortcutPicker.setShortcut(text)
            qconfig.set(self.configItem, self.shortcutPicker.shortcut())
        finally:
            self._syncing = False

    def resetToDefault(self):
        """Restore the default shortcut configured on the card or ``ConfigItem``."""
        self.setValue(self._defaultShortcut)
        self.shortcutChanged.emit(self.value())

    def _onPickerChanged(self, shortcut: str):
        if self._syncing:
            return
        self._syncing = True
        try:
            qconfig.set(self.configItem, shortcut)
        finally:
            self._syncing = False
        self.shortcutChanged.emit(shortcut)

    def _onConfigValueChanged(self, value):
        if self._syncing:
            return
        text = str(value or "")
        self._syncing = True
        try:
            self.shortcutPicker.setShortcut(text)
        finally:
            self._syncing = False
        self.shortcutChanged.emit(self.shortcutPicker.shortcut())
