# coding:utf-8
"""Qt Designer pilot registration entry & custom-widget UI loader helper (M17.3)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Optional

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QWidget

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.qt_designer.qfluentwidgets_plugin import (
    DESIGNER_AVAILABLE,
    PILOT_SPEC_MAP,
    PILOT_WIDGET_SPECS,
    export_sample_ui_xml,
    register_pilot_plugins,
)


class LiberUiLoader(QUiLoader):
    """QUiLoader subclass resolving registered lightweight Liber custom widgets."""

    def createWidget(self, className: str, parent: Optional[QWidget] = None, name: str = "") -> QWidget:
        spec = PILOT_SPEC_MAP.get(className)
        if spec is not None:
            widget = spec.factory(parent)
            if name:
                widget.setObjectName(name)
            return widget
        return super().createWidget(className, parent, name)


def load_ui_xml(xml_text: str, parent: Optional[QWidget] = None) -> QWidget:
    """Load a Designer ``.ui`` XML string containing pilot Liber custom widgets."""
    data = xml_text.encode("utf-8")
    buf = QBuffer()
    buf.setData(data)
    buf.open(QIODevice.ReadOnly)
    try:
        loader = LiberUiLoader(parent)
        widget = loader.load(buf, parent)
    finally:
        buf.close()
    if widget is None:
        raise RuntimeError("Failed to load UI XML via LiberUiLoader")
    return widget


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Qt Designer pilot plugin helper for PySide6-Fluent-Widgets-Liber")
    parser.add_argument("--list", action="store_true", help="List registered pilot lightweight widgets")
    parser.add_argument("--export-ui", type=Path, default=None, help="Export sample .ui XML file")
    parser.add_argument("--register", action="store_true", help="Register plugins with Qt Designer collection")
    args = parser.parse_args(argv)

    if args.register:
        count = register_pilot_plugins()
        print(f"Registered {count} pilot plugins (designer_available={DESIGNER_AVAILABLE})")

    if args.export_ui is not None:
        xml_text = export_sample_ui_xml()
        args.export_ui.parent.mkdir(parents=True, exist_ok=True)
        args.export_ui.write_text(xml_text, encoding="utf-8", newline="\n")
        print(f"Exported sample UI XML to {args.export_ui}")

    if args.list or (not args.register and args.export_ui is None):
        items = [
            {
                "name": s.name,
                "group": s.group,
                "header": s.classPath,
                "isContainer": s.isContainer,
                "toolTip": s.toolTip,
            }
            for s in PILOT_WIDGET_SPECS
        ]
        print(json.dumps({"designerAvailable": DESIGNER_AVAILABLE, "plugins": items}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
