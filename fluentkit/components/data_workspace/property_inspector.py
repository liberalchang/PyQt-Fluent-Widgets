# coding:utf-8
"""PropertyInspector: multi-object property inspector reusing PropertyGrid.

Detects mixed values across multiple selected objects, labels them explicitly,
and guarantees that editing one property NEVER overwrites untouched mixed fields.
"""

from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ..widgets._m4_utils import valuesEqual
from ..widgets.property_grid import PropertyGrid, PropertySpec, PropertyType


MIXED_PLACEHOLDER = "（多个值）"


class PropertyInspector(QWidget):
    """Engineering property inspector wrapping PropertyGrid with multi-selection safety."""

    propertiesCommitted = Signal(list, dict)  # objectIds, only_changed_fields
    valueChanged = Signal(str, object)
    selectionModeChanged = Signal(int)  # number of inspected objects

    def __init__(
        self,
        specs: Optional[Sequence[PropertySpec]] = None,
        *,
        idField: str = "id",
        showSearch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("propertyInspector")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._idField = str(idField)
        self._specs: List[PropertySpec] = list(specs) if specs else []
        self._objects: List[Dict[str, Any]] = []
        self._objectIds: List[Any] = []
        self._mixedKeys: Set[str] = set()
        self._dirtyKeys: Set[str] = set()
        self._syncing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self._headerLabel = QLabel("未选择对象", self)
        self._headerLabel.setAccessibleName("属性检查对象信息")
        root.addWidget(self._headerLabel)

        self._grid = PropertyGrid(
            properties=self._specs if self._specs else None,
            showSearch=showSearch,
            parent=self,
        )
        self._grid.valueChanged.connect(self._onPropertyValueChanged)
        root.addWidget(self._grid, 1)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def _applyDesignTokens(self):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.setStyleSheet(
            f"QWidget#propertyInspector {{ background-color: {bg}; color: {fg}; }}"
        )
        self._headerLabel.setStyleSheet(f"color: {sec}; background: transparent; padding: 2px 4px;")

    def propertyGrid(self) -> PropertyGrid:
        return self._grid

    def setSpecs(self, specs: Sequence[PropertySpec]):
        self._specs = list(specs)
        self._grid.setProperties(self._specs)
        if self._objects:
            self.inspectObjects(self._objects, idField=self._idField)

    def inspectedCount(self) -> int:
        return len(self._objects)

    def inspectedIds(self) -> List[Any]:
        return list(self._objectIds)

    def mixedKeys(self) -> Set[str]:
        return set(self._mixedKeys)

    def isMixed(self, key: str) -> bool:
        return key in self._mixedKeys

    def dirtyKeys(self) -> Set[str]:
        return set(self._dirtyKeys)

    def inspectObjects(
        self,
        objects: Sequence[Mapping[str, Any]],
        *,
        specs: Optional[Sequence[PropertySpec]] = None,
        idField: Optional[str] = None,
    ):
        """Load one or more objects, flagging keys whose values differ across the selection."""
        if idField is not None:
            self._idField = str(idField)
        if specs is not None:
            self._specs = list(specs)
            self._grid.setProperties(self._specs)

        self._objects = [dict(o) for o in objects]
        self._objectIds = [
            o.get(self._idField, idx) for idx, o in enumerate(self._objects)
        ]
        self._mixedKeys.clear()
        self._dirtyKeys.clear()

        count = len(self._objects)
        self.selectionModeChanged.emit(count)
        if count == 0:
            self._headerLabel.setText("未选择对象")
            self._grid.setEnabled(False)
            return
        self._grid.setEnabled(True)
        if count == 1:
            self._headerLabel.setText(f"已选 1 个对象：{self._objectIds[0]}")
        else:
            self._headerLabel.setText(f"已选 {count} 个对象（多选编辑模式）")

        self._syncing = True
        try:
            for spec in self._specs:
                key = spec.key
                present_vals = [o.get(key) for o in self._objects]
                first = present_vals[0]
                is_mixed = any(not valuesEqual(v, first) for v in present_vals[1:])
                row_entry = self._grid._entries.get(key)
                if is_mixed:
                    self._mixedKeys.add(key)
                    if row_entry is not None:
                        self._applyMixedHint(row_entry, True)
                        # Keep default aligned so untouched mixed row doesn't falsely show modified
                        row_entry.default = row_entry.value
                        self._grid._updateEntryModified(row_entry, emitSignal=False)
                else:
                    if row_entry is not None:
                        self._applyMixedHint(row_entry, False)
                    if first is not None:
                        self._grid.setValue(key, first, emitSignal=False)
                        self._grid.setDefault(key, first)
        finally:
            self._syncing = False

    def _applyMixedHint(self, entry: Any, mixed: bool):
        row = entry.row
        editor = entry.editor
        base_name = entry.spec.name
        if mixed:
            row._nameLabel.setText(f"{base_name} · 多值")
            row._nameLabel.setToolTip(f"{base_name}：{MIXED_PLACEHOLDER}，未修改不会覆盖原对象")
            if hasattr(editor, "setPlaceholderText"):
                editor.setPlaceholderText(MIXED_PLACEHOLDER)
            editor.setAccessibleName(f"{base_name}，{MIXED_PLACEHOLDER}")
        else:
            row._nameLabel.setText(base_name)
            row._nameLabel.setToolTip(entry.spec.description or "")
            if hasattr(editor, "setPlaceholderText"):
                editor.setPlaceholderText(entry.spec.placeholder)
            editor.setAccessibleName(base_name)

    def _onPropertyValueChanged(self, key: str, value: Any):
        if self._syncing or not self._objects:
            return
        # User explicitly modified this key -> resolve mixed state and apply ONLY this key!
        self._dirtyKeys.add(key)
        was_mixed = key in self._mixedKeys
        if was_mixed:
            self._mixedKeys.discard(key)
            entry = self._grid._entries.get(key)
            if entry is not None:
                self._applyMixedHint(entry, False)

        for obj in self._objects:
            obj[key] = value
        self.valueChanged.emit(key, value)
        self.propertiesCommitted.emit(list(self._objectIds), {key: value})

    def setPropertyValue(self, key: str, value: Any) -> bool:
        """Programmatically edit a single property, preserving untouched mixed fields."""
        if not self._objects:
            return False
        # Temporarily bypass syncing flag only if value differs; also handle setting back to mixed-equal value
        entry = self._grid._entries.get(key)
        if entry is None:
            return False
        was_mixed = key in self._mixedKeys
        ok = self._grid.setValue(key, value, emitSignal=True)
        if ok and was_mixed and key in self._mixedKeys:
            # Value happened to equal editor's previous internal value, so signal didn't fire
            self._onPropertyValueChanged(key, self._grid.getValue(key))
        return ok

    def pendingChanges(self) -> Dict[str, Any]:
        """Return ONLY keys explicitly modified by the user (never untouched mixed keys)."""
        return {k: self._grid.getValue(k) for k in self._dirtyKeys}

    def snapshotObjects(self) -> List[Dict[str, Any]]:
        return [dict(o) for o in self._objects]

    def resetEdits(self):
        """Clear dirty state and re-inspect current objects."""
        self._dirtyKeys.clear()
        if self._objects:
            self.inspectObjects(self._objects, idField=self._idField)
