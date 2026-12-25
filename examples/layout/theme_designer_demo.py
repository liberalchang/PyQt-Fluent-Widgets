# coding:utf-8
"""M13 主题设计器与设计体系组合示例。

展示 ThemeDesignerWidget、标准状态样例与真实控件（TopNavigationBar / CommandBar /
FluentForm / FluentDataGrid）在解耦令牌 + QSS 适配层下的联动效果。
"""

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    CommandBar,
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    FluentForm,
    FluentIcon,
    FormFieldSpec,
    FormFieldType,
    TopNavigationBar,
)
from qfluentwidgets.components.theme_designer import ThemeDesignerWidget


def build_composite_preview(parent: QWidget = None) -> QWidget:
    """Build a compact live preview mixing existing Liber widgets with M13 tokens."""
    host = QWidget(parent)
    host.setObjectName("M13CompositePreview")
    layout = QVBoxLayout(host)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(8)

    layout.addWidget(QLabel("组合验证：TopNavigationBar + CommandBar + FluentForm + FluentDataGrid", host))

    nav = TopNavigationBar(host)
    nav.addItem("overview", FluentIcon.HOME, "总览")
    nav.addItem("params", FluentIcon.SETTING, "参数配置")
    nav.addItem("logs", FluentIcon.DOCUMENT, "运行日志")
    nav.setCurrentItem("overview")
    layout.addWidget(nav)

    cmd = CommandBar(host)
    cmd.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    cmd.addAction(QAction(FluentIcon.ADD.icon(), "新建", cmd))
    cmd.addAction(QAction(FluentIcon.SAVE.icon(), "保存", cmd))
    dis = QAction(FluentIcon.DELETE.icon(), "删除（禁用）", cmd)
    dis.setEnabled(False)
    cmd.addAction(dis)
    layout.addWidget(cmd)

    split = QSplitter(Qt.Horizontal, host)
    form = FluentForm(
        [
            FormFieldSpec(key="project", label="方案名", fieldType=FormFieldType.TEXT, required=True, default="Mooe-Demo"),
            FormFieldSpec(key="offset", label="零点偏移", fieldType=FormFieldType.FLOAT, unit="mm", default=-2.5),
        ],
        parent=split,
    )
    grid = FluentDataGrid(
        columns=[
            DataColumn(key="id", title="通道", columnType=DataColumnType.TEXT),
            DataColumn(key="val", title="数值", columnType=DataColumnType.NUMBER, decimals=2, unit="mm"),
        ],
        parent=split,
    )
    grid.setRecords([{"id": "CH-01", "val": 12.34}, {"id": "CH-02", "val": -5.60}])
    split.addWidget(form)
    split.addWidget(grid)
    split.setSizes([300, 320])
    layout.addWidget(split, 1)
    return host


class ThemeDesignerDemoWindow(QWidget):
    """Standalone demo window hosting ThemeDesignerWidget with composite widget preview."""

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.setWindowTitle("M13 Fluent 设计体系 2.0 · 主题设计器示例")
        self.resize(1280, 820)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.compositePreview = build_composite_preview()
        self.compositePreview.setMaximumHeight(320)
        self.designer = ThemeDesignerWidget(self, customPreview=self.compositePreview)
        layout.addWidget(self.designer)

    def paintEvent(self, event):
        if self.property("_m13NativeBackdropActive"):
            from PySide6.QtGui import QPainter

            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def closeEvent(self, event):
        self.designer.cleanup()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    win = ThemeDesignerDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
