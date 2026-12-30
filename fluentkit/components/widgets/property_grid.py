# coding:utf-8
"""PropertyGrid: grouped, collapsible, searchable property editor preserving types,
units, ranges, enums, defaults, and modified indicators.
"""
from dataclasses import dataclass
from enum import Enum
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.theme_qss_adapter import build_scrollbar_qss
from .button import TransparentToolButton
from .combo_box import ComboBox
from .line_edit import LineEdit, SearchLineEdit
from .number_box import NumberBox
from .path_picker import PathMode, PathPicker
from .state_view import EmptyState
from .switch_button import SwitchButton
from .unit_spin_box import UnitSpec, UnitSpinBox
from ._m3_utils import drawFocusRing, isQtValid
from ._m4_utils import normalizeEnumOptions, valuesEqual


class PropertyType(Enum):
    """Supported property editor types for PropertyGrid."""

    TEXT = "text"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    ENUM = "enum"
    PATH = "path"
    CUSTOM = "custom"


@dataclass
class PropertySpec:
    """Specification for a single property inside PropertyGrid."""

    key: str
    name: str = ""
    group: str = "常规"
    valueType: PropertyType = PropertyType.TEXT
    default: Any = None
    value: Any = None
    description: str = ""
    unit: str = ""
    units: Optional[Union[Sequence[UnitSpec], Mapping[str, float]]] = None
    convertOnUnitChange: bool = True
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    step: Optional[float] = None
    decimals: Optional[int] = None
    options: Any = None
    placeholder: str = ""
    readOnly: bool = False
    enabled: bool = True
    visible: bool = True
    pathMode: PathMode = PathMode.FILE
    fileFilter: str = ""
    mustExist: Optional[bool] = None
    clampOnOutOfRange: bool = True
    editorFactory: Optional[Callable[["PropertySpec", QWidget], Any]] = None
    _hasExplicitValue: bool = False

    def __post_init__(self):
        if not self.name:
            self.name = self.key
        if not isinstance(self.valueType, PropertyType):
            self.valueType = PropertyType(str(self.valueType).lower())
        if self.value is None and self.default is not None:
            self.value = self.default
        elif self.default is None and self.value is not None:
            self.default = self.value
        elif self.value is None and self.default is None:
            if self.valueType == PropertyType.TEXT or self.valueType == PropertyType.PATH:
                self.default = ""
                self.value = ""
            elif self.valueType == PropertyType.INT:
                self.default = 0
                self.value = 0
            elif self.valueType == PropertyType.FLOAT:
                self.default = 0.0
                self.value = 0.0
            elif self.valueType == PropertyType.BOOL:
                self.default = False
                self.value = False


class _GroupHeaderButton(QWidget):
    """Keyboard-accessible collapsible group header with modified count badge."""

    toggled = Signal()

    def __init__(self, title: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._title = title
        self._collapsed = False
        self._modifiedCount = 0
        self._hovered = False
        self._focused = False

        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(6)

        self._chevronLabel = QLabel("▾", self)
        self._chevronLabel.setFixedWidth(14)
        self._chevronLabel.setAlignment(Qt.AlignCenter)

        self._titleLabel = QLabel(title, self)
        self._titleLabel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self._modBadge = QLabel(self)
        self._modBadge.hide()

        layout.addWidget(self._chevronLabel)
        layout.addWidget(self._titleLabel, 1)
        layout.addWidget(self._modBadge)

        self._applyStyle()

    def setTitle(self, title: str):
        self._title = title
        self._titleLabel.setText(title)
        self._updateAccessibleName()

    def setCollapsed(self, collapsed: bool):
        self._collapsed = bool(collapsed)
        self._chevronLabel.setText("▸" if self._collapsed else "▾")
        self._updateAccessibleName()
        self.update()

    def isCollapsed(self) -> bool:
        return self._collapsed

    def setModifiedCount(self, count: int):
        self._modifiedCount = max(0, int(count))
        if self._modifiedCount > 0:
            self._modBadge.setText(f"已改 {self._modifiedCount}")
            self._modBadge.show()
        else:
            self._modBadge.hide()
        self._updateAccessibleName()

    def _updateAccessibleName(self):
        state = "已收起" if self._collapsed else "已展开"
        suffix = f"，{self._modifiedCount} 项已修改" if self._modifiedCount > 0 else ""
        self.setAccessibleName(f"{self._title}，{state}{suffix}")

    def _applyStyle(self):
        h = designMetric("propertyGroupHeight", self, 34)
        fs = designMetric("formLabelFontSize", self, 13)
        self.setFixedHeight(h)
        f = getFont(fs)
        f.setBold(True)
        self._titleLabel.setFont(f)
        self._chevronLabel.setFont(getFont(fs))
        self._modBadge.setFont(getFont(max(10, fs - 2)))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        self._titleLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        self._chevronLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self._modBadge.setStyleSheet(f"color: {accent}; background: transparent;")
        self._updateAccessibleName()
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self._focused = True
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._focused = False
        self.update()
        super().focusOutEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.toggled.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.toggled.emit()
            event.accept()
            return
        if event.key() == Qt.Key_Left and not self._collapsed:
            self.toggled.emit()
            event.accept()
            return
        if event.key() == Qt.Key_Right and self._collapsed:
            self.toggled.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        r = designMetric("controlRadius", self, 4)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = semanticColor(
            SemanticColor.BG_HOVER if self._hovered else SemanticColor.BG_ALT,
            widget=self,
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, r, r)
        if self._focused:
            drawFocusRing(painter, rect, r, self)


class _PropertyRowWidget(QWidget):
    """Single property entry with modified accent bar, label, editor, and reset button."""

    resetRequested = Signal(str)

    def __init__(self, spec: PropertySpec, editor: QWidget, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.spec = spec
        self.editor = editor
        self._modified = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 6, 4)
        layout.setSpacing(8)

        self._labelContainer = QWidget(self)
        lc_layout = QVBoxLayout(self._labelContainer)
        lc_layout.setContentsMargins(0, 0, 0, 0)
        lc_layout.setSpacing(1)

        label_row = QHBoxLayout()
        label_row.setContentsMargins(0, 0, 0, 0)
        label_row.setSpacing(4)

        self._nameLabel = QLabel(spec.name, self._labelContainer)
        self._nameLabel.setWordWrap(False)
        self._modDot = QLabel("●", self._labelContainer)
        self._modDot.setToolTip("已修改（点击右侧恢复默认）")
        self._modDot.hide()
        label_row.addWidget(self._nameLabel)
        label_row.addWidget(self._modDot)
        label_row.addStretch(1)
        lc_layout.addLayout(label_row)

        self._descLabel = QLabel(spec.description, self._labelContainer)
        self._descLabel.setWordWrap(True)
        self._descLabel.setVisible(bool(spec.description))
        lc_layout.addWidget(self._descLabel)

        self._labelContainer.setMinimumWidth(min(84, designMetric("propertyLabelMinWidth", self, 120)))
        self._labelContainer.setMaximumWidth(116)
        if spec.description:
            self.setToolTip(spec.description)

        editor.setMinimumWidth(0)
        if editor.sizePolicy().horizontalPolicy() == QSizePolicy.Preferred:
            editor.setSizePolicy(QSizePolicy.Expanding, editor.sizePolicy().verticalPolicy())

        self._resetBtn = TransparentToolButton(FIF.SYNC, self)
        btn_size = designMetric("propertyResetButtonSize", self, 24)
        self._resetBtn.setFixedSize(btn_size, btn_size)
        self._resetBtn.setToolTip(f"恢复默认值：{spec.default!r}")
        self._resetBtn.setAccessibleName(f"恢复 {spec.name} 默认值")
        self._resetBtn.setVisible(False)
        self._resetBtn.clicked.connect(lambda: self.resetRequested.emit(self.spec.key))

        layout.addWidget(self._labelContainer, 0, Qt.AlignVCenter)
        layout.addWidget(editor, 1, Qt.AlignVCenter)
        layout.addWidget(self._resetBtn, 0, Qt.AlignVCenter)

        self._applyStyle()

    def setModified(self, modified: bool):
        modified = bool(modified)
        self._modified = modified
        self._modDot.setVisible(modified)
        self._resetBtn.setVisible(modified and not self.spec.readOnly and self.spec.enabled)
        self._resetBtn.setEnabled(modified and not self.spec.readOnly and self.spec.enabled)
        suffix = "（已修改）" if modified else ""
        self._nameLabel.setAccessibleName(f"{self.spec.name}{suffix}")
        self.update()

    def isModified(self) -> bool:
        return self._modified

    def _applyStyle(self):
        fs = designMetric("formLabelFontSize", self, 13)
        help_fs = designMetric("formHelpFontSize", self, 12)
        min_w = designMetric("propertyLabelMinWidth", self, 120)
        btn_size = designMetric("propertyResetButtonSize", self, 24)
        self._labelContainer.setMinimumWidth(min(84, min_w))
        self._labelContainer.setMaximumWidth(max(100, min(116, min_w)))
        self._resetBtn.setFixedSize(btn_size, btn_size)
        self._nameLabel.setFont(getFont(fs))
        self._descLabel.setFont(getFont(help_fs))
        self._modDot.setFont(getFont(max(8, fs - 4)))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        self._nameLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        self._descLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self._modDot.setStyleSheet(f"color: {accent}; background: transparent;")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        if self._modified:
            accent = semanticColor(SemanticColor.ACCENT, widget=self)
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent)
            bar_h = max(12, self.height() - 12)
            y = (self.height() - bar_h) / 2.0
            painter.drawRoundedRect(QRectF(2.0, y, 3.0, bar_h), 1.5, 1.5)
        # Subtle separator
        painter.setPen(QPen(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self), 1.0))
        painter.drawLine(8, self.height() - 1, self.width() - 4, self.height() - 1)


class _GroupEntry:
    def __init__(self, key: str, title: str, header: _GroupHeaderButton, body: QWidget, bodyLayout: QVBoxLayout):
        self.key = key
        self.title = title
        self.header = header
        self.body = body
        self.bodyLayout = bodyLayout
        self.collapsed = False
        self.propertyKeys: List[str] = []


class _PropertyEntry:
    def __init__(
        self,
        spec: PropertySpec,
        row: _PropertyRowWidget,
        editor: QWidget,
        getter: Callable[[], Any],
        setter: Callable[[Any], None],
        readOnlySetter: Optional[Callable[[bool], None]] = None,
    ):
        self.spec = spec
        self.row = row
        self.editor = editor
        self.getter = getter
        self.setter = setter
        self.readOnlySetter = readOnlySetter
        self.value = spec.value
        self.default = spec.default
        self.defaultUnit: str = editor.unit() if isinstance(editor, UnitSpinBox) else ""
        self.visible = bool(spec.visible)
        self.enabled = bool(spec.enabled)
        self.readOnly = bool(spec.readOnly)
        self.modified = False


class PropertyGrid(QWidget):
    """Grouped property inspector with search, collapse/expand, units, ranges, enums,
    default restoration, modified markers, and strict value type preservation.
    """

    valueChanged = Signal(str, object)
    unitChanged = Signal(str, str)
    propertyReset = Signal(str, object)
    modifiedChanged = Signal(str, bool)
    groupCollapsedChanged = Signal(str, bool)

    def __init__(
        self,
        properties: Optional[Sequence[PropertySpec]] = None,
        *,
        showSearch: bool = True,
        searchPlaceholder: str = "搜索属性名称…",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._groups: Dict[str, _GroupEntry] = {}
        self._entries: Dict[str, _PropertyEntry] = {}
        self._searchText = ""
        self._savedCollapsedBeforeSearch: Optional[Dict[str, bool]] = None
        self._syncing = False

        self._buildUi(showSearch=showSearch, searchPlaceholder=searchPlaceholder)
        designTokens.subscribe(self, self._onTokensChanged)

        if properties:
            self.setProperties(properties)

    def _buildUi(self, *, showSearch: bool, searchPlaceholder: str):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        self._searchEdit = SearchLineEdit(self)
        self._searchEdit.setPlaceholderText(searchPlaceholder)
        self._searchEdit.setClearButtonEnabled(True)
        self._searchEdit.setAccessibleName("搜索属性")
        self._searchEdit.textChanged.connect(self.setSearchText)
        self._searchEdit.setVisible(bool(showSearch))
        root.addWidget(self._searchEdit)

        self._scrollArea = QScrollArea(self)
        self._scrollArea.setWidgetResizable(True)
        self._scrollArea.setFrameShape(QFrame.NoFrame)
        self._scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._content = QWidget(self._scrollArea)
        self._contentLayout = QVBoxLayout(self._content)
        self._contentLayout.setContentsMargins(2, 2, 2, 2)
        self._contentLayout.setSpacing(6)

        self._noResultsState = EmptyState(
            title="未找到匹配属性",
            description="请调整搜索关键词或清除搜索条件。",
            icon=FIF.SEARCH,
            parent=self._content,
        )
        self._noResultsState.setPrimaryAction("清除搜索", self.clearSearch)
        self._noResultsState.hide()
        self._contentLayout.addWidget(self._noResultsState)
        self._contentLayout.addStretch(1)

        self._scrollArea.setWidget(self._content)
        root.addWidget(self._scrollArea, 1)

        self._applySurfaceStyle()

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applySurfaceStyle()
        for grp in self._groups.values():
            grp.header._applyStyle()
        for entry in self._entries.values():
            entry.row._applyStyle()

    def _applySurfaceStyle(self):
        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        self._scrollArea.setStyleSheet(
            f"QScrollArea {{ background: {bg}; border: none; }}\n"
            + build_scrollbar_qss(self)
        )
        self._scrollArea.viewport().setStyleSheet(f"background: {bg};")
        self._content.setStyleSheet(f"background: {bg};")

    # ------------------------------------------------------------------
    # Group management
    # ------------------------------------------------------------------
    def addGroup(self, key: str, title: Optional[str] = None, *, collapsed: bool = False):
        if key in self._groups:
            if title is not None:
                self._groups[key].title = title
                self._groups[key].header.setTitle(title)
            return self._groups[key]

        eff_title = title if title is not None else key
        header = _GroupHeaderButton(eff_title, self._content)
        header.setCollapsed(collapsed)
        header.toggled.connect(lambda k=key: self.setGroupCollapsed(k, not self.isGroupCollapsed(k)))

        body = QWidget(self._content)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 4)
        body_layout.setSpacing(0)
        body.setVisible(not collapsed)

        # Insert before trailing noResults + stretch
        insert_idx = max(0, self._contentLayout.count() - 2)
        self._contentLayout.insertWidget(insert_idx, header)
        self._contentLayout.insertWidget(insert_idx + 1, body)

        grp = _GroupEntry(key, eff_title, header, body, body_layout)
        grp.collapsed = bool(collapsed)
        self._groups[key] = grp
        return grp

    def groups(self) -> List[str]:
        return list(self._groups.keys())

    def setGroupCollapsed(self, group: str, collapsed: bool):
        grp = self._groups.get(group)
        if grp is None:
            return
        collapsed = bool(collapsed)
        if grp.collapsed == collapsed:
            return
        grp.collapsed = collapsed
        grp.header.setCollapsed(collapsed)
        grp.body.setVisible(not collapsed)
        self.groupCollapsedChanged.emit(group, collapsed)

    def isGroupCollapsed(self, group: str) -> bool:
        grp = self._groups.get(group)
        return grp.collapsed if grp is not None else False

    def expandAll(self):
        for k in list(self._groups.keys()):
            self.setGroupCollapsed(k, False)

    def collapseAll(self):
        for k in list(self._groups.keys()):
            self.setGroupCollapsed(k, True)

    # ------------------------------------------------------------------
    # Property building & type preservation
    # ------------------------------------------------------------------
    def setProperties(self, properties: Sequence[PropertySpec]):
        self.clear()
        for spec in properties:
            self.addProperty(spec)
        if self._searchText:
            self._applyFilter()

    def clear(self):
        for entry in list(self._entries.values()):
            entry.row.deleteLater()
        self._entries.clear()
        for grp in list(self._groups.values()):
            grp.header.deleteLater()
            grp.body.deleteLater()
        self._groups.clear()
        self._savedCollapsedBeforeSearch = None
        self._noResultsState.hide()

    def _createEditor(self, spec: PropertySpec, parent: QWidget):
        key = spec.key

        if spec.valueType == PropertyType.CUSTOM and spec.editorFactory is not None:
            created = spec.editorFactory(spec, parent)
            if isinstance(created, tuple) and len(created) == 4:
                widget, getter, setter, sig = created
                if sig is not None:
                    sig.connect(lambda *_a, k=key: self._onEditorValueChanged(k))
                return widget, getter, setter, None
            widget = created
            getter = (lambda w=widget: w.value()) if hasattr(widget, "value") else (lambda: None)
            setter = (lambda v, w=widget: w.setValue(v)) if hasattr(widget, "setValue") else (lambda _v: None)
            for sig_name in ("valueChanged", "textChanged", "currentIndexChanged", "toggled"):
                sig = getattr(widget, sig_name, None)
                if sig is not None and hasattr(sig, "connect"):
                    sig.connect(lambda *_a, k=key: self._onEditorValueChanged(k))
                    break
            return widget, getter, setter, None

        if spec.valueType in (PropertyType.INT, PropertyType.FLOAT):
            is_int = spec.valueType == PropertyType.INT
            decimals = 0 if is_int else (spec.decimals if spec.decimals is not None else 2)
            minimum = spec.minimum if spec.minimum is not None else (-1e9 if not is_int else -2147483648)
            maximum = spec.maximum if spec.maximum is not None else (1e9 if not is_int else 2147483647)
            step = spec.step if spec.step is not None else (1 if is_int else 0.1)
            init_val = 0 if spec.value is None else spec.value
            if spec.unit or spec.units is not None:
                editor = UnitSpinBox(
                    parent=parent,
                    value=float(init_val),
                    unit=spec.unit,
                    units=spec.units,
                    minimum=float(minimum),
                    maximum=float(maximum),
                    step=float(step),
                    decimals=decimals,
                    clampOnOutOfRange=spec.clampOnOutOfRange,
                    convertOnUnitChange=spec.convertOnUnitChange,
                    placeholder=spec.placeholder,
                )
                editor.unitChanged.connect(lambda u, k=key: self._onUnitChanged(k, u))
            else:
                editor = NumberBox(
                    parent=parent,
                    value=float(init_val),
                    minimum=float(minimum),
                    maximum=float(maximum),
                    step=float(step),
                    decimals=decimals,
                    clampOnOutOfRange=spec.clampOnOutOfRange,
                    placeholder=spec.placeholder,
                )
            editor.valueChanged.connect(lambda _v, k=key: self._onEditorValueChanged(k))

            def _get_num(w=editor, want_int=is_int):
                v = w.value()
                return int(round(v)) if want_int else float(v)

            def _set_num(v, w=editor):
                if v is None:
                    return
                w.setValue(float(v), clamp=True)

            return editor, _get_num, _set_num, (lambda ro, w=editor: w.setReadOnly(ro))

        if spec.valueType == PropertyType.BOOL:
            editor = SwitchButton(parent)
            editor.setOnText("开")
            editor.setOffText("关")
            editor.setChecked(bool(spec.value))
            editor._updateText()
            editor.checkedChanged.connect(lambda _v, k=key: self._onEditorValueChanged(k))

            def _get_bool(w=editor):
                return bool(w.isChecked())

            def _set_bool(v, w=editor):
                w.setChecked(bool(v))
                w._updateText()

            return editor, _get_bool, _set_bool, (lambda ro, w=editor: w.setEnabled((not ro) and self._entries[key].enabled))

        if spec.valueType == PropertyType.ENUM:
            editor = ComboBox(parent)
            options = normalizeEnumOptions(spec.options)
            for typed_val, label in options:
                editor.addItem(label, userData=typed_val)

            def _set_enum(v, w=editor):
                for i in range(w.count()):
                    if valuesEqual(w.itemData(i), v):
                        w.setCurrentIndex(i)
                        return
                # Fallback if not strictly equal (e.g. int 1 vs enum value)
                for i in range(w.count()):
                    if w.itemData(i) == v and type(w.itemData(i)) is type(v):
                        w.setCurrentIndex(i)
                        return

            def _get_enum(w=editor):
                idx = w.currentIndex()
                return w.itemData(idx) if idx >= 0 else None

            _set_enum(spec.value)
            editor.currentIndexChanged.connect(lambda _i, k=key: self._onEditorValueChanged(k))
            return editor, _get_enum, _set_enum, (lambda ro, w=editor: w.setEnabled((not ro) and self._entries[key].enabled))

        if spec.valueType == PropertyType.PATH:
            editor = PathPicker(
                parent=parent,
                mode=spec.pathMode,
                path="" if spec.value is None else str(spec.value),
                filter=spec.fileFilter,
                placeholder=spec.placeholder,
                mustExist=spec.mustExist,
            )
            editor.pathChanged.connect(lambda _v, k=key: self._onEditorValueChanged(k))
            return (
                editor,
                lambda w=editor: str(w.path()),
                lambda v, w=editor: w.setPath("" if v is None else str(v)),
                lambda ro, w=editor: w.setReadOnly(ro),
            )

        # Default: TEXT
        editor = LineEdit(parent)
        editor.setPlaceholderText(spec.placeholder)
        editor.setText("" if spec.value is None else str(spec.value))
        editor.setClearButtonEnabled(True)
        editor.textChanged.connect(lambda _v, k=key: self._onEditorValueChanged(k))
        return (
            editor,
            lambda w=editor: str(w.text()),
            lambda v, w=editor: w.setText("" if v is None else str(v)),
            lambda ro, w=editor: w.setReadOnly(ro),
        )

    def addProperty(self, spec: PropertySpec) -> QWidget:
        if spec.key in self._entries:
            raise ValueError(f"Duplicate property key: {spec.key!r}")
        grp = self.addGroup(spec.group)
        editor, getter, setter, ro_setter = self._createEditor(spec, grp.body)
        editor.setAccessibleName(spec.name)
        row = _PropertyRowWidget(spec, editor, grp.body)
        row.resetRequested.connect(self.resetProperty)
        grp.bodyLayout.addWidget(row)
        grp.propertyKeys.append(spec.key)

        entry = _PropertyEntry(spec, row, editor, getter, setter, ro_setter)
        # Preserve exact initial typed value
        raw_val = self._coerceValueForSpec(spec, spec.value)
        raw_def = self._coerceValueForSpec(spec, spec.default)
        entry.value = raw_val
        entry.default = raw_def
        self._entries[spec.key] = entry

        # Apply initial state without emitting change signals
        self._syncing = True
        try:
            setter(entry.value)
            # Always synchronize stored value/default with actual editor value
            # (e.g. clamped numeric bounds when default omitted, or ComboBox first item)
            actual = getter()
            if spec.valueType in (PropertyType.INT, PropertyType.FLOAT):
                entry.value = actual
                if not valuesEqual(raw_val, actual) and valuesEqual(raw_val, raw_def):
                    entry.default = actual
                    entry.spec.default = actual
            elif spec.valueType == PropertyType.ENUM and raw_val is None and actual is not None:
                entry.value = actual
                if raw_def is None:
                    entry.default = actual
                    entry.spec.default = actual
        finally:
            self._syncing = False

        if entry.readOnly and ro_setter is not None:
            ro_setter(True)
        editor.setEnabled(entry.enabled and not (entry.readOnly and spec.valueType in (PropertyType.BOOL, PropertyType.ENUM)))
        row.setVisible(entry.visible)
        self._updateEntryModified(entry, emitSignal=False)
        self._updateGroupModifiedCount(spec.group)
        return editor

    def _coerceValueForSpec(self, spec: PropertySpec, value: Any) -> Any:
        if value is None:
            return None
        if spec.valueType == PropertyType.INT:
            if isinstance(value, bool):
                raise TypeError(f"Boolean is not valid for INT property {spec.key!r}")
            return int(value)
        if spec.valueType == PropertyType.FLOAT:
            if isinstance(value, bool):
                raise TypeError(f"Boolean is not valid for FLOAT property {spec.key!r}")
            return float(value)
        if spec.valueType == PropertyType.BOOL:
            return bool(value)
        if spec.valueType in (PropertyType.TEXT, PropertyType.PATH):
            return str(value)
        return value

    def _updateEntryModified(self, entry: _PropertyEntry, *, emitSignal: bool = True):
        unit_changed = (
            isinstance(entry.editor, UnitSpinBox)
            and entry.editor.unit() != entry.defaultUnit
        )
        is_mod = unit_changed or (not valuesEqual(entry.value, entry.default))
        changed = is_mod != entry.modified
        entry.modified = is_mod
        entry.row.setModified(is_mod)
        if changed and emitSignal:
            self.modifiedChanged.emit(entry.spec.key, is_mod)

    def _updateGroupModifiedCount(self, groupKey: str):
        grp = self._groups.get(groupKey)
        if grp is None:
            return
        count = sum(1 for k in grp.propertyKeys if k in self._entries and self._entries[k].modified)
        grp.header.setModifiedCount(count)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _onEditorValueChanged(self, key: str):
        if self._syncing or key not in self._entries:
            return
        entry = self._entries[key]
        new_val = entry.getter()
        if valuesEqual(entry.value, new_val):
            return
        entry.value = new_val
        self._updateEntryModified(entry, emitSignal=True)
        self._updateGroupModifiedCount(entry.spec.group)
        self.valueChanged.emit(key, entry.value)

    def _onUnitChanged(self, key: str, unit: str):
        if key not in self._entries:
            return
        entry = self._entries[key]
        if not self._syncing:
            # Keep stored numeric value aligned with converted UnitSpinBox value
            new_val = entry.getter()
            val_changed = not valuesEqual(entry.value, new_val)
            entry.value = new_val
            self._updateEntryModified(entry, emitSignal=True)
            self._updateGroupModifiedCount(entry.spec.group)
            if val_changed:
                self.valueChanged.emit(key, entry.value)
        self.unitChanged.emit(key, unit)

    # ------------------------------------------------------------------
    # Values, units, state, and reset API
    # ------------------------------------------------------------------
    def propertyEditor(self, key: str) -> Optional[QWidget]:
        entry = self._entries.get(key)
        return entry.editor if entry is not None else None

    def getValue(self, key: str, default: Any = None) -> Any:
        entry = self._entries.get(key)
        return entry.value if entry is not None else default

    def value(self, key: str, default: Any = None) -> Any:
        return self.getValue(key, default)

    def values(self) -> Dict[str, Any]:
        return {k: e.value for k, e in self._entries.items()}

    def _validateSettableValue(self, entry: _PropertyEntry, value: Any) -> Tuple[bool, Any]:
        """Validate/coerce a programmatic value against type, enum options, finiteness, and bounds."""
        try:
            typed = self._coerceValueForSpec(entry.spec, value)
        except (TypeError, ValueError):
            return False, None

        if entry.spec.valueType == PropertyType.ENUM:
            cb = entry.editor
            if isinstance(cb, ComboBox):
                matched = False
                for i in range(cb.count()):
                    if valuesEqual(cb.itemData(i), typed):
                        matched = True
                        break
                if not matched:
                    return False, None
        elif entry.spec.valueType in (PropertyType.INT, PropertyType.FLOAT):
            if typed is None:
                return False, None
            if not math.isfinite(float(typed)):
                return False, None
            if isinstance(entry.editor, NumberBox) and not entry.editor.clampOnOutOfRange():
                if float(typed) < entry.editor.minimum() or float(typed) > entry.editor.maximum():
                    return False, None
        return True, typed

    def setValue(self, key: str, value: Any, *, emitSignal: bool = True) -> bool:
        entry = self._entries.get(key)
        if entry is None:
            return False
        ok, typed = self._validateSettableValue(entry, value)
        if not ok:
            return False
        old_val = entry.value
        self._syncing = True
        try:
            entry.setter(typed)
            # Keep stored value strictly synchronized with actual editor value (e.g. clamped bounds)
            actual = entry.getter()
            entry.value = actual
        finally:
            self._syncing = False
        changed = not valuesEqual(old_val, entry.value)
        self._updateEntryModified(entry, emitSignal=emitSignal)
        self._updateGroupModifiedCount(entry.spec.group)
        if changed and emitSignal:
            self.valueChanged.emit(key, entry.value)
        return True

    def setValues(self, values: Mapping[str, Any], *, emitSignal: bool = True):
        for k, v in values.items():
            if k in self._entries:
                self.setValue(k, v, emitSignal=emitSignal)

    def setDefault(self, key: str, default: Any, *, unit: Optional[str] = None):
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.default = self._coerceValueForSpec(entry.spec, default)
        entry.spec.default = entry.default
        if isinstance(entry.editor, UnitSpinBox):
            if unit is not None:
                entry.defaultUnit = str(unit)
            else:
                entry.defaultUnit = entry.editor.unit()
        self._updateEntryModified(entry, emitSignal=True)
        self._updateGroupModifiedCount(entry.spec.group)

    def unit(self, key: str) -> str:
        entry = self._entries.get(key)
        if entry is not None and isinstance(entry.editor, UnitSpinBox):
            return entry.editor.unit()
        return ""

    def setUnit(self, key: str, unit: str) -> bool:
        entry = self._entries.get(key)
        if entry is not None and isinstance(entry.editor, UnitSpinBox):
            entry.editor.setUnit(unit)
            return True
        return False

    def baseValue(self, key: str) -> Optional[float]:
        entry = self._entries.get(key)
        if entry is not None and isinstance(entry.editor, UnitSpinBox):
            return entry.editor.baseValue()
        return None

    def isModified(self, key: str) -> bool:
        entry = self._entries.get(key)
        return entry.modified if entry is not None else False

    def modifiedKeys(self) -> List[str]:
        return [k for k, e in self._entries.items() if e.modified]

    def hasModifications(self) -> bool:
        return any(e.modified for e in self._entries.values())

    def resetProperty(self, key: str) -> bool:
        entry = self._entries.get(key)
        if entry is None:
            return False
        was_modified = entry.modified
        if isinstance(entry.editor, UnitSpinBox) and entry.defaultUnit and entry.editor.unit() != entry.defaultUnit:
            self._syncing = True
            try:
                entry.editor.setUnit(entry.defaultUnit, convert=True)
            finally:
                self._syncing = False
            self.unitChanged.emit(key, entry.defaultUnit)
        self.setValue(key, entry.default, emitSignal=True)
        if was_modified:
            self.propertyReset.emit(key, entry.default)
        return True

    def resetGroup(self, group: str) -> int:
        grp = self._groups.get(group)
        if grp is None:
            return 0
        count = 0
        for key in grp.propertyKeys:
            entry = self._entries.get(key)
            if entry is not None and entry.modified:
                self.resetProperty(key)
                count += 1
        return count

    def resetAll(self) -> int:
        count = 0
        for key in list(self._entries.keys()):
            if self._entries[key].modified:
                self.resetProperty(key)
                count += 1
        return count

    def setPropertyEnabled(self, key: str, enabled: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.enabled = bool(enabled)
        entry.spec.enabled = entry.enabled
        entry.editor.setEnabled(entry.enabled and not (entry.readOnly and entry.spec.valueType in (PropertyType.BOOL, PropertyType.ENUM)))
        entry.row.setModified(entry.modified)

    def setPropertyReadOnly(self, key: str, readOnly: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.readOnly = bool(readOnly)
        entry.spec.readOnly = entry.readOnly
        if entry.readOnlySetter is not None:
            entry.readOnlySetter(entry.readOnly)
        entry.row.setModified(entry.modified)

    def setPropertyVisible(self, key: str, visible: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.visible = bool(visible)
        entry.spec.visible = entry.visible
        self._applyFilter()

    # ------------------------------------------------------------------
    # Search (auto-expands matches and restores group states on clear)
    # ------------------------------------------------------------------
    def searchText(self) -> str:
        return self._searchText

    def setSearchText(self, text: str):
        query = "" if text is None else str(text).strip()
        if self._searchEdit.text().strip() != query:
            self._searchEdit.blockSignals(True)
            self._searchEdit.setText("" if text is None else str(text))
            self._searchEdit.blockSignals(False)

        was_searching = bool(self._searchText)
        now_searching = bool(query)

        if not was_searching and now_searching:
            # Snapshot exact group collapsed state before expanding matches
            self._savedCollapsedBeforeSearch = {k: g.collapsed for k, g in self._groups.items()}

        self._searchText = query

        if was_searching and not now_searching:
            self._restoreGroupStatesAfterSearch()
        else:
            self._applyFilter()

    def clearSearch(self):
        self.setSearchText("")

    def _restoreGroupStatesAfterSearch(self):
        snapshot = self._savedCollapsedBeforeSearch
        self._savedCollapsedBeforeSearch = None
        self._noResultsState.hide()

        for entry in self._entries.values():
            entry.row.setVisible(entry.visible)

        for key, grp in self._groups.items():
            has_visible = any(self._entries[pk].visible for pk in grp.propertyKeys if pk in self._entries)
            grp.header.setVisible(has_visible)
            if snapshot is not None and key in snapshot:
                grp.collapsed = snapshot[key]
                grp.header.setCollapsed(grp.collapsed)
                grp.body.setVisible(has_visible and not grp.collapsed)
            else:
                grp.body.setVisible(has_visible and not grp.collapsed)

    def _applyFilter(self):
        needle = self._searchText.lower()
        if not needle:
            self._restoreGroupStatesAfterSearch()
            return

        total_matched = 0
        for key, grp in self._groups.items():
            group_matches = 0
            for pk in grp.propertyKeys:
                entry = self._entries.get(pk)
                if entry is None:
                    continue
                if not entry.visible:
                    entry.row.setVisible(False)
                    continue
                spec = entry.spec
                haystack = f"{spec.name} {spec.key} {spec.description} {grp.title}".lower()
                matched = needle in haystack
                entry.row.setVisible(matched)
                if matched:
                    group_matches += 1
            total_matched += group_matches
            grp.header.setVisible(group_matches > 0)
            if group_matches > 0:
                grp.collapsed = False
                grp.header.setCollapsed(False)
                grp.body.setVisible(True)
            else:
                grp.body.setVisible(False)

        self._noResultsState.setVisible(total_matched == 0 and bool(self._entries))
