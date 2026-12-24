# coding:utf-8
"""M5 专业布局综合示例：AdaptiveLayout / AdaptiveGridLayout / AdaptivePanel / ListDetailsView / FluentDockWidget。

运行方式（请在当前源码根目录下执行）：
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m examples.layout.professional_layout_demo
"""
from pathlib import Path
import sys

# 直接以脚本路径启动时，确保优先加载当前源码根目录而非环境中的旧版安装包
_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if __name__ == "__main__" and (_REPO_ROOT not in sys.path or sys.path[0] != _REPO_ROOT):
    if _REPO_ROOT in sys.path:
        sys.path.remove(_REPO_ROOT)
    sys.path.insert(0, _REPO_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    AdaptiveGridLayout,
    AdaptiveLayout,
    AdaptivePanel,
    AdaptivePanelCompactMode,
    BodyLabel,
    Breakpoint,
    CaptionLabel,
    CardWidget,
    ComboBox,
    DataColumn,
    DataColumnType,
    DensityMode,
    FlowLayout,
    FluentDataGrid,
    FluentDockHost,
    FluentDockWidget,
    FluentForm,
    FormFieldSpec,
    FormFieldType,
    LineEdit,
    ListDetailItem,
    ListDetailsView,
    PrimaryPushButton,
    PropertyGrid,
    PropertySpec,
    PropertyType,
    PushButton,
    SemanticColor,
    StatusBadge,
    StatusLevel,
    StrongBodyLabel,
    SwitchButton,
    Tag,
    TagVariant,
    TextEdit,
    Theme,
    colorToQss,
    designTokens,
    isReducedMotion,
    semanticColor,
    setDensity,
    setReducedMotion,
    setTheme,
)


def _makeMetricCard(title: str, value: str, badge_text: str, level: StatusLevel) -> CardWidget:
    card = CardWidget()
    layout = QVBoxLayout(card)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.setSpacing(6)
    top = QHBoxLayout()
    top.addWidget(CaptionLabel(title, card), 1)
    top.addWidget(StatusBadge(badge_text, level, card, showDot=True))
    layout.addLayout(top)
    layout.addWidget(StrongBodyLabel(value, card))
    layout.addWidget(BodyLabel("随可用宽度自动换列并保持等高。", card))
    card.setMinimumWidth(140)
    card.setMinimumHeight(92)
    return card


def _makeThemedScroll(object_name: str, parent=None):
    scroll = QScrollArea(parent)
    scroll.setObjectName(object_name)
    scroll.setWidgetResizable(True)
    scroll.setMinimumWidth(0)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    inner = QWidget()
    inner.setObjectName(f"{object_name}Content")
    scroll.setWidget(inner)
    return scroll, inner


class ProfessionalLayoutDemo(FluentDockHost):
    """基于真实 QMainWindow 停靠能力的 M5 专业布局组合演示窗口。"""

    def __init__(self):
        super().__init__(stateVersion=1)
        self.setWindowTitle("M5 专业布局综合示例 — PySide6-Fluent-Widgets-Liber")
        self.resize(1180, 760)
        self._savedState = None
        self._docksVisible = True

        self._buildCentralWorkspace()
        self._buildDocks()
        self._buildStatusBar()
        self._buildMenuBar()

        designTokens.subscribe(self, self._applyDemoTheme)
        self._applyDemoTheme()

        # 捕获初始默认停靠布局，便于一键恢复
        self.captureDefaultLayout()

    def _buildCentralWorkspace(self):
        central = QWidget(self)
        central.setMinimumWidth(0)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # 顶部控制栏：使用 FlowLayout 自动换行，确保窄屏下可自由收缩至 < 500px
        toolbar = CardWidget(central)
        toolbar.setObjectName("demoToolbar")
        toolbar.setMinimumWidth(0)
        tb_layout = FlowLayout(toolbar, needAni=False, isTight=True)
        tb_layout.setContentsMargins(10, 8, 10, 8)
        tb_layout.setHorizontalSpacing(8)
        tb_layout.setVerticalSpacing(6)

        self.themeCombo = ComboBox(toolbar)
        self.themeCombo.addItems(["浅色", "深色"])
        self.themeCombo.setToolTip("切换浅色/深色主题")
        self.themeCombo.currentIndexChanged.connect(
            lambda idx: setTheme(Theme.DARK if idx == 1 else Theme.LIGHT)
        )
        tb_layout.addWidget(self.themeCombo)

        self.densityCombo = ComboBox(toolbar)
        self.densityCombo.addItems(["标准", "紧凑", "宽松"])
        self.densityCombo.setToolTip("切换三档密度")
        self.densityCombo.currentIndexChanged.connect(self._onDensityChanged)
        tb_layout.addWidget(self.densityCombo)

        self.motionSwitch = SwitchButton("少动效", toolbar)
        self.motionSwitch.setChecked(isReducedMotion())
        self.motionSwitch.checkedChanged.connect(setReducedMotion)
        tb_layout.addWidget(self.motionSwitch)

        self.toggleDocksBtn = PushButton("隐藏停靠栏", toolbar)
        self.toggleDocksBtn.setToolTip("一键隐藏/显示全部停靠面板，方便体验窄屏断点")
        self.toggleDocksBtn.clicked.connect(self._onToggleAllDocks)
        tb_layout.addWidget(self.toggleDocksBtn)

        self.saveBtn = PushButton("保存布局", toolbar)
        self.saveBtn.clicked.connect(self._onSaveLayout)
        tb_layout.addWidget(self.saveBtn)

        self.restoreBtn = PushButton("恢复已保存", toolbar)
        self.restoreBtn.clicked.connect(self._onRestoreLayout)
        tb_layout.addWidget(self.restoreBtn)

        self.resetBtn = PrimaryPushButton("恢复默认", toolbar)
        self.resetBtn.clicked.connect(self._onResetDefaultLayout)
        tb_layout.addWidget(self.resetBtn)

        self.bpBadge = StatusBadge("宽屏 ≥1008", StatusLevel.INFO, toolbar, showDot=True)
        self.bpBadge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.bpBadge.setMinimumWidth(112)
        tb_layout.addWidget(self.bpBadge)

        root.addWidget(toolbar)

        # 标签页演示其余 4 个核心响应式组件
        self.tabs = QTabWidget(central)
        self.tabs.setMinimumWidth(0)
        self.tabs.addTab(self._buildAdaptiveTab(), "自适应布局")
        self.tabs.addTab(self._buildAdaptivePanelTab(), "自适应面板")
        self.tabs.addTab(self._buildListDetailsTab(), "列表详情")
        root.addWidget(self.tabs, 1)

        self.setCentralWidget(central)
        self.tabs.currentChanged.connect(lambda _idx: self._refreshBreakpointBadge())
        self.adaptivePanel.breakpointChanged.connect(lambda _bp: self._refreshBreakpointBadge())
        self.listDetails.breakpointChanged.connect(lambda _bp: self._refreshBreakpointBadge())
        self._refreshBreakpointBadge()

    def _buildAdaptiveTab(self) -> QWidget:
        page, container = _makeThemedScroll("adaptiveScroll")
        outer = QVBoxLayout(container)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(12)

        # 1. AdaptiveLayout（宽屏并排 -> 中屏两列收缩 -> 窄屏单列堆叠）
        outer.addWidget(StrongBodyLabel("AdaptiveLayout（宽屏并排 / 中屏收缩 / 窄屏单列）", container))
        row_host = QWidget(container)
        row_host.setMinimumWidth(0)
        self.adaptiveLayout = AdaptiveLayout(row_host)
        self.adaptiveLayout.setContentsMargins(0, 0, 0, 0)
        self.adaptiveLayout.breakpointChanged.connect(self._onBreakpointChanged)

        summary_card = CardWidget(row_host)
        summary_card.setMinimumWidth(180)
        sl = QVBoxLayout(summary_card)
        sl.setContentsMargins(10, 10, 10, 10)
        sl.addWidget(StrongBodyLabel("主数据概览（M4 FluentDataGrid）", summary_card))
        grid_table = FluentDataGrid(
            columns=[
                DataColumn("name", "名称", DataColumnType.TEXT, stretch=True),
                DataColumn("size", "大小 (KB)", DataColumnType.NUMBER, width=90),
                DataColumn("status", "状态", DataColumnType.STATUS, width=88),
            ],
            records=[
                {"id": 1, "name": "config.json", "size": 12.4, "status": "正常"},
                {"id": 2, "name": "map_office.pcd", "size": 4820.0, "status": "已同步"},
                {"id": 3, "name": "route_plan.yaml", "size": 34.8, "status": "待校验"},
            ],
            checkable=False,
            showToolbar=False,
            showFooter=False,
            parent=summary_card,
        )
        grid_table.setMinimumWidth(0)
        grid_table.setMinimumHeight(170)
        sl.addWidget(grid_table)

        form_card = CardWidget(row_host)
        form_card.setMinimumWidth(180)
        fl = QVBoxLayout(form_card)
        fl.setContentsMargins(10, 10, 10, 10)
        fl.addWidget(StrongBodyLabel("快速参数（M4 FluentForm）", form_card))
        quick_form = FluentForm(
            fields=[
                FormFieldSpec("project", "工程名", FormFieldType.TEXT, default="Fluent 工作区", required=True),
                FormFieldSpec("limit", "最大缓存", FormFieldType.FLOAT, default=256.0, unit="MB", minimum=16, maximum=4096),
            ],
            parent=form_card,
        )
        quick_form.setMinimumWidth(0)
        fl.addWidget(quick_form)
        fl.addStretch(1)

        self.adaptiveLayout.addWidget(summary_card)
        self.adaptiveLayout.addWidget(form_card)
        self.adaptiveLayout.setItemStretch(summary_card, 2)
        self.adaptiveLayout.setItemStretch(form_card, 1)
        outer.addWidget(row_host)

        # 2. AdaptiveGridLayout（自动换列卡片网格）
        outer.addWidget(StrongBodyLabel("AdaptiveGridLayout（按可用逻辑宽度自动换列）", container))
        grid_host = QWidget(container)
        grid_host.setMinimumWidth(0)
        self.adaptiveGrid = AdaptiveGridLayout(grid_host, minItemWidth=180)
        self.adaptiveGrid.setContentsMargins(0, 0, 0, 0)
        self.adaptiveGrid.columnCountChanged.connect(
            lambda cols: self.statusBar().showMessage(f"网格列数已切换为 {cols} 列", 2500)
        )
        cards = [
            ("活跃节点", "16", "在线", StatusLevel.SUCCESS),
            ("待审核任务", "4", "待处理", StatusLevel.WARNING),
            ("异常告警", "1", "警告", StatusLevel.ERROR),
            ("吞吐速率", "128 MB/s", "稳定", StatusLevel.INFO),
            ("主题模式", "动态跟随", "M2", StatusLevel.NEUTRAL),
            ("停靠宿主", "QMainWindow", "原生", StatusLevel.SUCCESS),
        ]
        for title, val, btext, lvl in cards:
            self.adaptiveGrid.addWidget(_makeMetricCard(title, val, btext, lvl))
        outer.addWidget(grid_host)
        outer.addStretch(1)
        return page

    def _buildAdaptivePanelTab(self) -> QWidget:
        wrapper = QWidget()
        wrapper.setMinimumWidth(0)
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        bar = FlowLayout(needAni=False, isTight=True)
        bar.setContentsMargins(8, 6, 8, 2)
        bar.setHorizontalSpacing(8)
        bar.setVerticalSpacing(6)
        self.panelModeToggle = PushButton("窄屏切换为单页模式", wrapper)
        self.panelModeToggle.clicked.connect(self._togglePanelCompactMode)
        open_btn = PrimaryPushButton("打开/展开面板", wrapper)
        open_btn.clicked.connect(lambda: self.adaptivePanel.openPanel())
        bar.addWidget(self.panelModeToggle)
        bar.addWidget(open_btn)
        layout.addLayout(bar)

        self.adaptivePanel = AdaptivePanel(
            parent=wrapper,
            panelTitle="属性与筛选",
            panelSide="right",
            compactMode=AdaptivePanelCompactMode.DRAWER,
        )
        self.adaptivePanel.setMinimumWidth(0)

        main_content = CardWidget()
        main_content.setMinimumWidth(0)
        ml = QVBoxLayout(main_content)
        ml.setContentsMargins(14, 14, 14, 14)
        ml.addWidget(StrongBodyLabel("主工作区", main_content))
        ml.addWidget(BodyLabel("缩放窗口宽度观察面板在宽屏并排、中屏收缩、窄屏抽屉/单页之间切换。", main_content))
        tags = FlowLayout(needAni=False, isTight=True)
        tags.setHorizontalSpacing(6)
        tags.setVerticalSpacing(6)
        tags.addWidget(Tag("并排 ≥1008", TagVariant.INFO, main_content))
        tags.addWidget(Tag("收缩 641–1007", TagVariant.WARNING, main_content))
        tags.addWidget(Tag("抽屉/单页 ≤640", TagVariant.SUCCESS, main_content))
        ml.addLayout(tags)
        ml.addStretch(1)

        side_note = QWidget()
        side_note.setMinimumWidth(0)
        snl = QVBoxLayout(side_note)
        snl.setContentsMargins(10, 10, 10, 10)
        snl.addWidget(CaptionLabel("以下编辑内容在跨断点切换时保持不变：", side_note))
        edit = LineEdit(side_note)
        edit.setText("未保存的筛选备注")
        snl.addWidget(edit)
        snl.addWidget(
            PropertyGrid(
                properties=[
                    PropertySpec("gridCols", "网格最小列宽", "布局", PropertyType.INT, default=180, minimum=120, maximum=420, unit="px"),
                    PropertySpec("showBorder", "显示边框", "外观", PropertyType.BOOL, default=True),
                ],
                showSearch=False,
                parent=side_note,
            ),
            1,
        )

        self.adaptivePanel.setContentWidget(main_content)
        self.adaptivePanel.setPanelWidget(side_note)
        layout.addWidget(self.adaptivePanel, 1)
        return wrapper

    def _buildListDetailsTab(self) -> QWidget:
        self.listDetails = ListDetailsView()
        self.listDetails.setMinimumWidth(0)
        sample_items = [
            ListDetailItem(f"item-{i}", f"设备节点 #{i:02d}", f"区域 {chr(65 + i % 4)} · 延迟 {12 + i} ms", {"index": i})
            for i in range(1, 25)
        ]

        def _makeDetailEditor(item_id, item_data):
            scroll, inner = _makeThemedScroll("detailItemScroll")
            form = QFormLayout(inner)
            form.setContentsMargins(14, 14, 14, 14)
            form.setSpacing(10)
            form.addRow("标识", QLabel(str(item_id), inner))
            edit = LineEdit(inner)
            edit.setText(f"可在此编辑 {item_id}（切换断点保留）")
            form.addRow("备注编辑", edit)
            notes = TextEdit(inner)
            notes.setPlainText("\n".join(f"历史日志第 {k} 行：状态正常。" for k in range(1, 35)))
            notes.setMinimumHeight(260)
            form.addRow("日志滚动区", notes)
            return scroll

        self.listDetails.setDetailFactory(_makeDetailEditor)
        self.listDetails.setItems(sample_items)
        self.listDetails.selectItem("item-1")
        return self.listDetails

    def _buildDocks(self):
        # 左停靠面板：导航树/快捷入口
        left_dock = FluentDockWidget("导航资源", parent=self, objectName="dock_explorer")
        left_dock.setMinimumWidth(120)
        left_box = QWidget(left_dock)
        ll = QVBoxLayout(left_box)
        ll.setContentsMargins(8, 8, 8, 8)
        left_tip = BodyLabel("支持四向停靠、浮动、合并与重开。", left_box)
        left_tip.setWordWrap(True)
        ll.addWidget(left_tip)
        ll.addWidget(Tag("dock_explorer", TagVariant.NEUTRAL, left_box))
        ll.addStretch(1)
        left_dock.setWidget(left_box)
        self.addDock(left_dock, Qt.DockWidgetArea.LeftDockWidgetArea)

        # 右停靠面板 1：属性检查器
        prop_dock = FluentDockWidget("属性检查器", parent=self, objectName="dock_properties")
        prop_dock.setMinimumWidth(140)
        prop_grid = PropertyGrid(
            properties=[
                PropertySpec("title", "工作区标题", "基本", PropertyType.TEXT, default="M5 布局演示"),
                PropertySpec("gutter", "栅格间距", "布局", PropertyType.INT, default=12, minimum=0, maximum=48, unit="px"),
                PropertySpec("density", "密度模式", "外观", PropertyType.ENUM, default="Standard", options=["Compact", "Standard", "Comfortable"]),
            ],
            parent=prop_dock,
        )
        prop_dock.setWidget(prop_grid)
        self.addDock(prop_dock, Qt.DockWidgetArea.RightDockWidgetArea)

        # 右停靠面板 2：与属性检查器标签合并
        layers_dock = FluentDockWidget("图层列表", parent=self, objectName="dock_layers")
        layers_dock.setMinimumWidth(140)
        layers_box = QWidget(layers_dock)
        lyl = QVBoxLayout(layers_box)
        lyl.setContentsMargins(8, 8, 8, 8)
        layers_tip = BodyLabel("与「属性检查器」标签合并。", layers_box)
        layers_tip.setWordWrap(True)
        lyl.addWidget(layers_tip)
        lyl.addStretch(1)
        layers_dock.setWidget(layers_box)
        self.addDock(layers_dock, Qt.DockWidgetArea.RightDockWidgetArea)
        self.tabifyDocks(prop_dock, layers_dock)

        # 顶停靠面板：状态提示
        top_dock = FluentDockWidget("快捷监控", parent=self, objectName="dock_monitor")
        top_box = QWidget(top_dock)
        tl = QHBoxLayout(top_box)
        tl.setContentsMargins(10, 6, 10, 6)
        tl.addWidget(StatusBadge("宿主：FluentDockHost (QMainWindow)", StatusLevel.SUCCESS, top_box, showDot=True))
        tl.addStretch(1)
        top_dock.setWidget(top_box)
        self.addDock(top_dock, Qt.DockWidgetArea.TopDockWidgetArea)

        # 底停靠面板：日志输出（使用 Fluent TextEdit 自动适配浅/深主题）
        bottom_dock = FluentDockWidget("输出日志", parent=self, objectName="dock_output")
        self.outputEdit = TextEdit(bottom_dock)
        self.outputEdit.setReadOnly(True)
        self.outputEdit.setMinimumHeight(72)
        self.outputEdit.setPlainText("[M5] 默认停靠布局已就绪。拖动标题栏可停靠到四向或浮动；可点击「隐藏停靠栏」体验窄屏断点。")
        bottom_dock.setWidget(self.outputEdit)
        self.addDock(bottom_dock, Qt.DockWidgetArea.BottomDockWidgetArea)

        for d in self.dockWidgets():
            d.visibilityChanged.connect(lambda _vis: self._syncDockToggleButton())
        self._syncDockToggleButton()

    def _buildStatusBar(self):
        # 使用原生 QMainWindow.statusBar()（QStatusBar），由 FluentDockHost 统一应用 M2 浅/深主题
        self.statusBar().showMessage("就绪 — 可隐藏停靠栏并拖动窗口宽度体验三档断点")

    def _buildMenuBar(self):
        view_menu = self.createViewMenu("视图（停靠面板）")
        self.menuBar().addMenu(view_menu)

    def _applyDemoTheme(self):
        bg_base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        bg_surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))

        # 覆盖演示内的原生 QScrollArea，确保深/浅色模式下无白底白字或黑底黑字
        extra_qss = f"""
            QScrollArea#adaptiveScroll,
            QScrollArea#detailItemScroll {{
                background: {bg_base};
                border: none;
            }}
            QWidget#adaptiveScrollContent,
            QWidget#detailItemScrollContent {{
                background: {bg_base};
                color: {text};
            }}
            QWidget#adaptiveScrollContent QLabel,
            QWidget#detailItemScrollContent QLabel {{
                color: {text};
                background: transparent;
            }}
            FluentDockWidget > QWidget {{
                background: {bg_surface};
                color: {text};
            }}
            QTabWidget::pane {{
                border: 1px solid {border};
                background: {bg_base};
            }}
        """
        for obj_name in ("adaptiveScroll", "detailItemScroll"):
            for sa in self.findChildren(QScrollArea, obj_name):
                sa.setStyleSheet(extra_qss)
        if hasattr(self, "tabs"):
            self.tabs.setStyleSheet(extra_qss)

    def _onDensityChanged(self, index: int):
        mapping = {0: DensityMode.STANDARD, 1: DensityMode.COMPACT, 2: DensityMode.COMFORTABLE}
        setDensity(mapping.get(index, DensityMode.STANDARD))

    def _activeTabBreakpoint(self) -> Breakpoint:
        idx = self.tabs.currentIndex() if hasattr(self, "tabs") else 0
        if idx == 1 and hasattr(self, "adaptivePanel"):
            return self.adaptivePanel.breakpoint()
        if idx == 2 and hasattr(self, "listDetails"):
            return self.listDetails.breakpoint()
        if hasattr(self, "adaptiveLayout"):
            return self.adaptiveLayout.currentBreakpoint()
        return Breakpoint.EXPANDED

    def _refreshBreakpointBadge(self):
        bp = self._activeTabBreakpoint()
        labels = {
            Breakpoint.COMPACT: ("窄屏 ≤640", StatusLevel.WARNING),
            Breakpoint.MEDIUM: ("中屏 641–1007", StatusLevel.INFO),
            Breakpoint.EXPANDED: ("宽屏 ≥1008", StatusLevel.SUCCESS),
        }
        text, level = labels.get(bp, (bp.value.upper(), StatusLevel.INFO))
        self.bpBadge.setText(text)
        self.bpBadge.setLevel(level)

    def _onBreakpointChanged(self, bp: Breakpoint):
        self._refreshBreakpointBadge()
        if hasattr(self, "outputEdit"):
            self.outputEdit.append(f"[断点] AdaptiveLayout 切换至 {bp.value}")

    def _anyDockVisible(self) -> bool:
        return any(not d.isHidden() for d in self.dockWidgets())

    def _syncDockToggleButton(self):
        visible = self._anyDockVisible()
        self._docksVisible = visible
        if hasattr(self, "toggleDocksBtn"):
            self.toggleDocksBtn.setText("隐藏停靠栏" if visible else "显示停靠栏")

    def _onToggleAllDocks(self):
        target_visible = not self._anyDockVisible()
        for dock in self.dockWidgets():
            dock.setVisible(target_visible)
        self._syncDockToggleButton()
        self.statusBar().showMessage(
            "已显示停靠面板" if target_visible else "已隐藏停靠面板 — 可继续缩窄窗口至 ≤640px",
            2500,
        )

    def _togglePanelCompactMode(self):
        if self.adaptivePanel.compactMode() == AdaptivePanelCompactMode.DRAWER:
            self.adaptivePanel.setCompactMode(AdaptivePanelCompactMode.SINGLE_PAGE)
            self.panelModeToggle.setText("窄屏切换为抽屉模式")
        else:
            self.adaptivePanel.setCompactMode(AdaptivePanelCompactMode.DRAWER)
            self.panelModeToggle.setText("窄屏切换为单页模式")

    def _onSaveLayout(self):
        self._savedState = self.saveLayoutState()
        self.outputEdit.append(f"[布局] 已保存当前布局快照（{self._savedState.size()} 字节）。")
        self.statusBar().showMessage("已保存当前停靠布局", 2500)

    def _onRestoreLayout(self):
        if self._savedState is None:
            self.statusBar().showMessage("尚未保存布局快照", 2500)
            return
        ok = self.restoreLayoutState(self._savedState)
        self._syncDockToggleButton()
        self.outputEdit.append(f"[布局] 恢复已保存布局：{'成功' if ok else '失败'}。")

    def _onResetDefaultLayout(self):
        ok = self.restoreDefaultLayout()
        self._syncDockToggleButton()
        self.outputEdit.append(f"[布局] 恢复默认布局：{'成功' if ok else '失败'}。")
        self.statusBar().showMessage("已恢复默认停靠布局", 2500)


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    win = ProfessionalLayoutDemo()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
