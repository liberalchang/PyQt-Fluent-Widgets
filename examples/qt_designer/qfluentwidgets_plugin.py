# coding:utf-8
"""Qt Designer custom widget plugin pilot for lightweight Liber widgets (M17.3 Batch C).

Design-time safety guarantees:
- Registers ONLY lightweight, pure-Qt widgets (no GPU/Vispy, no QtWebEngine,
  no network requests, no AI model loading, and no background threads/services).
- Pure metadata specs are exposed independently of ``PySide6.QtDesigner`` so CI
  and minimal environments can inspect the registry cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QWidget

try:
    from PySide6.QtDesigner import (
        QDesignerCustomWidgetInterface,
        QPyDesignerCustomWidgetCollection,
    )
    DESIGNER_AVAILABLE = True
except ImportError:  # pragma: no cover
    DESIGNER_AVAILABLE = False
    QDesignerCustomWidgetInterface = object  # type: ignore[misc,assignment]
    QPyDesignerCustomWidgetCollection = None  # type: ignore[assignment]


DESIGNER_GROUP = "PySide6-Fluent-Widgets-Liber"


@dataclass(frozen=True)
class DesignerWidgetSpec:
    """Metadata descriptor for one lightweight Qt Designer widget plugin."""

    name: str
    classPath: str  # import module
    factory: Callable[[Optional[QWidget]], QWidget]
    group: str = DESIGNER_GROUP
    toolTip: str = ""
    whatsThis: str = ""
    isContainer: bool = False
    defaultWidth: int = 180
    defaultHeight: int = 36

    def dom_xml(self) -> str:
        widget = ET.Element("widget", {"class": self.name, "name": self._default_object_name()})
        geom = ET.SubElement(widget, "property", {"name": "geometry"})
        rect = ET.SubElement(geom, "rect")
        for tag, val in (("x", "0"), ("y", "0"), ("width", str(self.defaultWidth)), ("height", str(self.defaultHeight))):
            el = ET.SubElement(rect, tag)
            el.text = val
        return ET.tostring(widget, encoding="unicode")

    def _default_object_name(self) -> str:
        return self.name[0].lower() + self.name[1:]


def _create_number_box(parent: Optional[QWidget] = None) -> QWidget:
    from qfluentwidgets import NumberBox

    return NumberBox(parent, value=0.0, minimum=0.0, maximum=100.0, step=1.0)


def _create_unit_spin_box(parent: Optional[QWidget] = None) -> QWidget:
    from qfluentwidgets import UnitSpinBox

    return UnitSpinBox(parent, value=10.0, units=[("mm", 1.0), ("cm", 10.0), ("m", 1000.0)])


def _create_path_picker(parent: Optional[QWidget] = None) -> QWidget:
    from qfluentwidgets import PathPicker

    return PathPicker(parent, placeholder="请选择路径…")


def _create_status_badge(parent: Optional[QWidget] = None) -> QWidget:
    from qfluentwidgets import StatusBadge, StatusLevel

    return StatusBadge("就绪", level=StatusLevel.SUCCESS, parent=parent, showDot=True)


def _create_tag(parent: Optional[QWidget] = None) -> QWidget:
    from qfluentwidgets import Tag, TagVariant

    return Tag("标签", variant=TagVariant.INFO, parent=parent)


# Explicitly curated lightweight widget list (NO Vispy, NO ECharts/WebEngine, NO AI network widgets).
PILOT_WIDGET_SPECS: Tuple[DesignerWidgetSpec, ...] = (
    DesignerWidgetSpec(
        name="NumberBox",
        classPath="qfluentwidgets",
        factory=_create_number_box,
        toolTip="Fluent 数值输入框（支持范围、步进与校验）",
        whatsThis="PySide6-Fluent-Widgets-Liber 轻量数值输入控件。",
        defaultWidth=180,
        defaultHeight=34,
    ),
    DesignerWidgetSpec(
        name="UnitSpinBox",
        classPath="qfluentwidgets",
        factory=_create_unit_spin_box,
        toolTip="带单位换算的数值输入控件",
        whatsThis="PySide6-Fluent-Widgets-Liber 单位换算输入控件。",
        defaultWidth=210,
        defaultHeight=34,
    ),
    DesignerWidgetSpec(
        name="PathPicker",
        classPath="qfluentwidgets",
        factory=_create_path_picker,
        toolTip="文件/目录路径选择控件",
        whatsThis="PySide6-Fluent-Widgets-Liber 路径选择控件。",
        defaultWidth=280,
        defaultHeight=34,
    ),
    DesignerWidgetSpec(
        name="StatusBadge",
        classPath="qfluentwidgets",
        factory=_create_status_badge,
        toolTip="语义状态徽标",
        whatsThis="PySide6-Fluent-Widgets-Liber 状态徽标控件。",
        defaultWidth=96,
        defaultHeight=26,
    ),
    DesignerWidgetSpec(
        name="Tag",
        classPath="qfluentwidgets",
        factory=_create_tag,
        toolTip="可分类与变体化的轻量标签",
        whatsThis="PySide6-Fluent-Widgets-Liber 标签控件。",
        defaultWidth=84,
        defaultHeight=26,
    ),
)

PILOT_SPEC_MAP: Dict[str, DesignerWidgetSpec] = {s.name: s for s in PILOT_WIDGET_SPECS}


class _BaseLiberDesignerPlugin(QDesignerCustomWidgetInterface):
    """QDesignerCustomWidgetInterface adapter bound to one DesignerWidgetSpec."""

    _spec: DesignerWidgetSpec

    def __init__(self, parent=None):
        super().__init__(parent)
        self._initialized = False

    def initialize(self, _core):
        if self._initialized:
            return
        self._initialized = True

    def isInitialized(self) -> bool:
        return self._initialized

    def createWidget(self, parent: Optional[QWidget] = None) -> QWidget:
        return self._spec.factory(parent)

    def name(self) -> str:
        return self._spec.name

    def group(self) -> str:
        return self._spec.group

    def icon(self) -> QIcon:
        return QIcon()

    def toolTip(self) -> str:
        return self._spec.toolTip

    def whatsThis(self) -> str:
        return self._spec.whatsThis

    def isContainer(self) -> bool:
        return self._spec.isContainer

    def includeFile(self) -> str:
        return self._spec.classPath

    def domXml(self) -> str:
        return self._spec.dom_xml()


def build_plugin_classes() -> List[type]:
    """Create concrete Qt Designer plugin classes for all pilot widgets."""
    classes: List[type] = []
    for spec in PILOT_WIDGET_SPECS:
        cls = type(f"{spec.name}Plugin", (_BaseLiberDesignerPlugin,), {"_spec": spec})
        classes.append(cls)
    return classes


PLUGIN_CLASSES: List[type] = build_plugin_classes()


def register_pilot_plugins() -> int:
    """Register all pilot lightweight widgets into QPyDesignerCustomWidgetCollection."""
    if not DESIGNER_AVAILABLE or QPyDesignerCustomWidgetCollection is None:
        return 0
    for cls in PLUGIN_CLASSES:
        QPyDesignerCustomWidgetCollection.registerCustomWidget(
            cls,
            module="examples.qt_designer.qfluentwidgets_plugin",
            xml=cls._spec.dom_xml(),
            tool_tip=cls._spec.toolTip,
            group=cls._spec.group,
            container=cls._spec.isContainer,
        )
    return len(PLUGIN_CLASSES)


def export_sample_ui_xml(widget_names: Optional[List[str]] = None) -> str:
    """Export a minimal valid Qt Designer ``.ui`` XML document using pilot widgets."""
    names = widget_names or [s.name for s in PILOT_WIDGET_SPECS]
    ui = ET.Element("ui", {"version": "4.0"})
    cls_el = ET.SubElement(ui, "class")
    cls_el.text = "LiberPilotForm"
    root = ET.SubElement(ui, "widget", {"class": "QWidget", "name": "LiberPilotForm"})
    geom = ET.SubElement(root, "property", {"name": "geometry"})
    rect = ET.SubElement(geom, "rect")
    for tag, val in (("x", "0"), ("y", "0"), ("width", "480"), ("height", "360")):
        el = ET.SubElement(rect, tag)
        el.text = val
    layout = ET.SubElement(root, "layout", {"class": "QVBoxLayout", "name": "verticalLayout"})

    for name in names:
        spec = PILOT_SPEC_MAP.get(name)
        if spec is None:
            raise KeyError(f"Unknown pilot widget for Designer UI export: {name}")
        item = ET.SubElement(layout, "item")
        w = ET.SubElement(item, "widget", {"class": spec.name, "name": spec._default_object_name()})
        # Keep minimal geometry hint for readability
        p = ET.SubElement(w, "property", {"name": "toolTip"})
        s = ET.SubElement(p, "string")
        s.text = spec.toolTip

    custom_widgets = ET.SubElement(ui, "customwidgets")
    for name in names:
        spec = PILOT_SPEC_MAP[name]
        cw = ET.SubElement(custom_widgets, "customwidget")
        for tag, val in (("class", spec.name), ("extends", "QWidget"), ("header", spec.classPath)):
            el = ET.SubElement(cw, tag)
            el.text = val

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(ui, encoding="unicode") + "\n"
