# coding:utf-8
"""Runnable M14 data workspace demo showcasing:
1. FileManagerPage running on a 100,000-record MockPagedDataSource (pageSize=100) + FilterBuilder
2. Multi-object PropertyInspector (mixed values never overwritten)
3. FluentTreeGrid with lazy on-demand child loading
4. VirtualListView over 100,000 records
5. FrozenColumnTableView & GroupedDataModel

Run with:
    python examples/data_workspace/m14_data_workspace_demo.py
"""

import sys
from typing import Any, List, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    DragOnlySplitter,
    PropertySpec,
    PropertyType,
    SemanticColor,
    colorToQss,
    designTokens,
    semanticColor,
)
from qfluentwidgets.components.data_workspace import (
    FluentTreeGrid,
    FrozenColumnTableView,
    GroupedDataModel,
    MockPagedDataSource,
    PropertyInspector,
    TreeGridNode,
    VirtualListView,
)
from qfluentwidgets.components.widgets.data_grid import DataColumn, DataColumnType, FluentDataGridModel
from examples.liber_gallery.pages.file_manager_page import FileManagerPage


def _build_tree_demo() -> FluentTreeGrid:
    roots = [
        TreeGridNode(
            nodeId=f"dir-{i}",
            data={"name": f"工程目录_{i:02d}", "kind": "目录", "count": f"{i * 12 + 5} 项"},
            hasChildren=True,
        )
        for i in range(1, 6)
    ]

    def _loader(node_id: Any, callback):
        children = [
            TreeGridNode(
                nodeId=f"{node_id}-sub-{j}",
                data={"name": f"{node_id}_asset_{j:02d}.pcd", "kind": "点云", "count": f"{j * 320} KB"},
                hasChildren=(j == 1 and str(node_id).count("-") < 2),
            )
            for j in range(1, 5)
        ]
        callback(children)

    return FluentTreeGrid(
        columns=[("name", "名称"), ("kind", "类型"), ("count", "信息")],
        roots=roots,
        loader=_loader,
    )


def _build_virtual_list_demo() -> VirtualListView:
    def _provider(offset: int, limit: int):
        return [
            {"id": offset + i + 1, "name": f"记录 #{offset + i + 1:06d} — sensor_frame_{offset + i:06d}.pcd"}
            for i in range(limit)
        ]

    return VirtualListView(
        totalCount=100_000,
        provider=_provider,
        pageSize=200,
        maxCachedPages=4,
    )


def _build_frozen_grouping_demo() -> QWidget:
    wrap = QWidget()
    layout = QVBoxLayout(wrap)
    splitter = DragOnlySplitter(Qt.Vertical, wrap)
    splitter.setHandleWidth(6)

    cols = [
        DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=70),
        DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT, width=180),
        DataColumn(key="type_label", title="类型", columnType=DataColumnType.TEXT, width=100),
        DataColumn(key="owner", title="负责人", columnType=DataColumnType.TEXT, width=120),
        DataColumn(key="size_kb", title="大小(KB)", columnType=DataColumnType.NUMBER, width=120),
    ]
    sample_records = [
        {"id": i + 1, "name": f"asset_{i:03d}.pcd", "type_label": ("点云" if i % 2 == 0 else "文档"), "owner": ("vision" if i % 3 == 0 else "qa"), "size_kb": 120.0 + i * 15}
        for i in range(40)
    ]
    flat_model = FluentDataGridModel(columns=cols, records=sample_records, checkable=False, idField="id")
    frozen = FrozenColumnTableView(flat_model, frozenColumnCount=2)
    splitter.addWidget(frozen)

    grouped_model = GroupedDataModel(
        columns=[("name", "名称"), ("owner", "负责人"), ("size_kb", "大小(KB)")],
        records=sample_records,
        groupBy="type_label",
        idField="id",
    )
    grouped_view = QTreeView(splitter)
    grouped_view.setObjectName("m14GroupedTreeView")
    grouped_view.setModel(grouped_model)
    grouped_view.expandAll()
    splitter.addWidget(grouped_view)

    layout.addWidget(splitter, 1)
    return wrap


def build_demo_window() -> QWidget:
    win = QWidget()
    win.setObjectName("m14DataWorkspaceDemo")
    win.setAttribute(Qt.WA_StyledBackground, True)
    win.setWindowTitle("M14 数据与表单工作区演示（10 万条异步分页 / 属性多选 / 树网格 / 虚拟列表）")
    win.resize(1180, 760)
    root = QVBoxLayout(win)
    root.setContentsMargins(8, 8, 8, 8)

    tabs = QTabWidget(win)
    tabs.setObjectName("m14DataTabs")

    # Tab 1: FileManagerPage + 100k MockPagedDataSource + FilterBuilder + PropertyInspector
    split = DragOnlySplitter(Qt.Horizontal, tabs)
    split.setHandleWidth(6)
    source = MockPagedDataSource(totalSynthetic=100_000, delayMs=20)
    fm = FileManagerPage(pageSize=100)
    fm.attachDataSource(source, pageSize=100, showFilterBuilder=True, maxCachedPages=3)
    split.addWidget(fm)

    inspector = PropertyInspector(
        specs=[
            PropertySpec("name", "名称", group="基础", valueType=PropertyType.TEXT),
            PropertySpec("owner", "负责人", group="基础", valueType=PropertyType.TEXT),
            PropertySpec("type_label", "类型", group="基础", valueType=PropertyType.TEXT),
            PropertySpec("readonly", "只读", group="权限", valueType=PropertyType.BOOL),
        ],
        idField="id",
    )
    inspector.setMinimumWidth(260)
    split.addWidget(inspector)
    split.setStretchFactor(0, 4)
    split.setStretchFactor(1, 1)

    def _sync_inspector():
        selected = fm.grid.selectedRecords()
        inspector.inspectObjects(selected)

    fm.grid.selectionChanged.connect(_sync_inspector)
    tabs.addTab(split, "10万分页与属性检查")

    # Tab 2: Lazy Tree Grid
    tabs.addTab(_build_tree_demo(), "按需加载树网格")

    # Tab 3: Virtualized List
    tabs.addTab(_build_virtual_list_demo(), "10万虚拟化列表")

    # Tab 4: Frozen Columns & Grouping
    tabs.addTab(_build_frozen_grouping_demo(), "冻结列与分组")

    root.addWidget(tabs, 1)

    def _apply_style(*_args):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=win))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=win))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=win))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=win))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=win))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=win))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=win))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=win))
        win.setStyleSheet(
            f"""
            QWidget#m14DataWorkspaceDemo {{
                background-color: {bg};
                color: {fg};
            }}
            QTabWidget#m14DataTabs::pane {{
                background-color: {bg};
                border: 1px solid {border};
                top: -1px;
            }}
            QTabWidget#m14DataTabs QTabBar::tab {{
                background-color: transparent;
                color: {sec};
                border: none;
                border-bottom: 2px solid transparent;
                padding: 6px 14px;
                margin-right: 4px;
            }}
            QTabWidget#m14DataTabs QTabBar::tab:hover {{
                background-color: {hover};
                color: {fg};
            }}
            QTabWidget#m14DataTabs QTabBar::tab:selected {{
                background-color: {surface};
                color: {fg};
                border-bottom: 2px solid {accent};
            }}
            QTreeView#m14GroupedTreeView {{
                background-color: {surface};
                color: {fg};
                border: 1px solid {border};
                alternate-background-color: {alt};
            }}
            QTreeView#m14GroupedTreeView QHeaderView::section {{
                background-color: {alt};
                color: {fg};
                border: none;
                border-bottom: 1px solid {border};
                padding: 4px 8px;
            }}
            """
        )

    designTokens.subscribe(win, _apply_style)
    _apply_style()
    return win


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    win = build_demo_window()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
