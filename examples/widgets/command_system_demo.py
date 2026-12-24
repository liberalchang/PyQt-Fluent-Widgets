# coding:utf-8
"""
M6 命令体系中文组合示例

运行方式（从当前源码根目录执行）:
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/widgets/command_system_demo.py
    或
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m examples.widgets.command_system_demo
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QHeaderView,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    Action,
    BodyLabel,
    CaptionLabel,
    CardWidget,
    CheckBox,
    CommandManager,
    CommandPalette,
    DensityMode,
    FluentIcon,
    LineEdit,
    MenuBar,
    PushButton,
    ResponsiveCommandBar,
    Slider,
    StrongBodyLabel,
    SubtitleLabel,
    TableWidget,
    Theme,
    designTokens,
    setDensity,
    setTheme,
)


class CommandSystemDemo(QWidget):
    """演示 CommandManager、CommandPalette 与升级后的 ResponsiveCommandBar。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("M6 命令体系组合示例")
        self.resize(980, 680)

        self._execCounts = {}
        self._lastSource = "-"
        self._manager = CommandManager(self, maxRecent=6)
        self._manager.commandExecuted.connect(self._onCommandExecuted)
        self._manager.shortcutConflict.connect(self._onShortcutConflict)
        self._manager.recentChanged.connect(self._updateRecentLabel)

        self._buildCommands()
        self._buildUi()
        self._bindSurfaces()
        self._refreshCounterTable()

    def _buildCommands(self):
        specs = [
            ("file.new", "新建文件", FluentIcon.ADD, "Ctrl+N", "文件", 100, True, ["create", "new", "新建"], False),
            ("file.open", "打开文件", FluentIcon.FOLDER, "Ctrl+O", "文件", 95, True, ["open", "load", "打开"], False),
            ("file.save", "保存文件", FluentIcon.SAVE, "Ctrl+S", "文件", 90, True, ["save", "write", "保存"], False),
            ("edit.undo", "撤销", FluentIcon.RETURN, "Ctrl+Z", "编辑", 80, False, ["undo", "撤销"], False),
            ("edit.find", "查找内容", FluentIcon.SEARCH, "Ctrl+F", "编辑", 70, False, ["find", "search", "查找"], False),
            ("view.grid", "显示网格", FluentIcon.TILES, "Ctrl+G", "视图", 40, False, ["grid", "toggle", "网格"], True),
            ("file.autosave", "自动保存", FluentIcon.SYNC, "", "文件", 30, False, ["autosave", "自动"], True),
            ("file.export", "导出报告", FluentIcon.DOWNLOAD, "Ctrl+E", "文件", 20, False, ["export", "pdf", "导出"], False),
            ("tools.run", "运行校验", FluentIcon.PLAY, "F5", "工具", 60, False, ["run", "check", "运行"], False),
            ("tools.debug", "调试诊断", FluentIcon.DEVELOPER_TOOLS, "Ctrl+Shift+D", "工具", 10, False, ["debug", "诊断"], False),
            ("help.about", "关于命令体系", FluentIcon.INFO, "", "帮助", -10, False, ["about", "help", "关于"], False),
        ]

        for cid, text, icon, shortcut, group, priority, pinned, keywords, checkable in specs:
            act = Action(icon, text, self)
            if shortcut:
                act.setShortcut(shortcut)
            act.setShortcutContext(Qt.WindowShortcut)
            act.setCheckable(checkable)
            if cid == "file.autosave":
                act.setChecked(True)
            if cid == "tools.debug":
                act.setVisible(False)
            self._manager.register(
                cid,
                act,
                group=group,
                priority=priority,
                pinned=pinned,
                keywords=keywords,
                description=f"{group} · {text}",
                handler=lambda checked=False, c=cid: self._handleCommand(c, checked),
            )

        # 互斥对齐模式 QActionGroup 示例（演示点击已选中项保持同步且仅触发一次）
        self._alignGroup = QActionGroup(self)
        self._alignGroup.setExclusive(True)
        for cid, text, icon in (
            ("align.left", "左对齐", FluentIcon.ALIGNMENT),
            ("align.center", "居中对齐", FluentIcon.LAYOUT),
        ):
            act = QAction(icon.icon(), text, self)
            act.setCheckable(True)
            if cid == "align.left":
                act.setChecked(True)
            self._alignGroup.addAction(act)
            self._manager.register(
                cid,
                act,
                group="对齐",
                priority=15,
                keywords=["align", text],
                handler=lambda checked=False, c=cid: self._handleCommand(c, checked),
            )

    def _handleCommand(self, commandId: str, checked: bool = False):
        self._execCounts[commandId] = self._execCounts.get(commandId, 0) + 1
        state_str = f"（勾选={checked}）" if self._manager.action(commandId).isCheckable() else ""
        self.statusLabel.setText(f"已执行：{commandId} {state_str}，累计 {self._execCounts[commandId]} 次")

    def _onCommandExecuted(self, commandId: str):
        self._refreshCounterTable()

    def _onShortcutConflict(self, commandId: str, otherId: str, shortcutText: str):
        self.statusLabel.setText(f"检测到快捷键冲突：{commandId} 与 {otherId} 均为 {shortcutText}")

    def _buildUi(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        titleCol = QVBoxLayout()
        titleCol.addWidget(SubtitleLabel("命令体系组合演示（M6）", self))
        titleCol.addWidget(
            CaptionLabel(
                "所有入口共享同一份真实 QAction：菜单、命令栏、更多溢出菜单、命令面板（Ctrl+K）与原生快捷键。",
                self,
            )
        )
        header.addLayout(titleCol, 1)

        self.paletteBtn = PushButton(FluentIcon.SEARCH, "命令面板 (Ctrl+K)", self)
        self.paletteBtn.clicked.connect(self._openPalette)
        header.addWidget(self.paletteBtn)
        root.addLayout(header)

        # 顶部菜单栏
        self.menuBar = MenuBar(self)
        self.fileMenu = self.menuBar.addMenu("文件")
        self.editMenu = self.menuBar.addMenu("编辑")
        self.toolsMenu = self.menuBar.addMenu("工具")
        root.addWidget(self.menuBar)

        # 命令栏演示容器（可通过滑块模拟宽/中/窄宽度）
        self.barCard = CardWidget(self)
        barLayout = QVBoxLayout(self.barCard)
        barLayout.setContentsMargins(12, 10, 12, 10)
        barLayout.setSpacing(8)

        sliderRow = QHBoxLayout()
        sliderRow.addWidget(StrongBodyLabel("命令栏模拟宽度：", self.barCard))
        self.widthSlider = Slider(Qt.Horizontal, self.barCard)
        self.widthSlider.setRange(220, 900)
        self.widthSlider.setValue(900)
        self.widthSlider.valueChanged.connect(self._onBarWidthChanged)
        sliderRow.addWidget(self.widthSlider, 1)
        self.widthValueLabel = CaptionLabel("900 px（宽屏图文）", self.barCard)
        self.widthValueLabel.setMinimumWidth(140)
        sliderRow.addWidget(self.widthValueLabel)
        barLayout.addLayout(sliderRow)

        self.commandBar = ResponsiveCommandBar(self.barCard)
        self.commandBar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.commandBar.setAdaptiveDisplayMode(True)
        self.commandBar.setAdaptiveBreakpoints(compactWidth=440)
        self.commandBar.setFixedWidth(900)
        barLayout.addWidget(self.commandBar)
        root.addWidget(self.barCard)

        # 动态控制区
        ctrlRow = QHBoxLayout()
        self.inputEdit = LineEdit(self)
        self.inputEdit.setPlaceholderText("在此输入并按 Ctrl+K 打开命令面板，Esc/Enter 后焦点应回到这里")
        ctrlRow.addWidget(self.inputEdit, 1)

        self.toggleExportBtn = PushButton("禁用导出", self)
        self.toggleExportBtn.clicked.connect(self._toggleExportEnabled)
        ctrlRow.addWidget(self.toggleExportBtn)

        self.toggleDebugBtn = PushButton("显示调试", self)
        self.toggleDebugBtn.clicked.connect(self._toggleDebugVisible)
        ctrlRow.addWidget(self.toggleDebugBtn)

        self.langBtn = PushButton("面板语言：中", self)
        self.langBtn.clicked.connect(self._togglePaletteLanguage)
        ctrlRow.addWidget(self.langBtn)

        self.themeBtn = PushButton("切换深色", self)
        self.themeBtn.clicked.connect(self._toggleTheme)
        ctrlRow.addWidget(self.themeBtn)

        self.densityBtn = PushButton("密度：标准", self)
        self.densityBtn.clicked.connect(self._cycleDensity)
        ctrlRow.addWidget(self.densityBtn)

        self.adaptiveCheck = CheckBox("自适应显示", self)
        self.adaptiveCheck.setChecked(True)
        self.adaptiveCheck.toggled.connect(self.commandBar.setAdaptiveDisplayMode)
        ctrlRow.addWidget(self.adaptiveCheck)

        root.addLayout(ctrlRow)

        # 状态与最近使用
        statusRow = QHBoxLayout()
        self.statusLabel = BodyLabel("就绪：点击任一命令或使用 Ctrl+K / Ctrl+S 测试执行计数。", self)
        statusRow.addWidget(self.statusLabel, 1)
        self.recentLabel = CaptionLabel("最近使用：暂无", self)
        statusRow.addWidget(self.recentLabel)
        root.addLayout(statusRow)

        # 执行计数表
        self.table = TableWidget(self)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["命令 ID", "名称", "快捷键", "状态", "固定/优先级", "执行次数"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(TableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

        # 命令面板与快捷键
        self.palette = CommandPalette(self._manager, self, language="zh")
        self._paletteShortcut = QAction("打开命令面板", self)
        self._paletteShortcut.setShortcut("Ctrl+K")
        self._paletteShortcut.setShortcutContext(Qt.WindowShortcut)
        self._paletteShortcut.triggered.connect(self._openPalette)
        self.addAction(self._paletteShortcut)

        self._manager.commandUpdated.connect(lambda _cid: self._refreshCounterTable())

    def _bindSurfaces(self):
        # 宿主原生快捷键
        self._manager.bindWidget(self)

        # 菜单栏绑定
        self._manager.bindMenu(self.fileMenu, ["file.new", "file.open", "file.save", "file.autosave", "file.export"])
        self._manager.bindMenu(self.editMenu, ["edit.undo", "edit.find", "align.left", "align.center"])
        self._manager.bindMenu(self.toolsMenu, ["tools.run", "tools.debug", "view.grid", "help.about"])

        # 命令栏绑定（含分隔符、固定项、高低优先级和隐藏项）
        self._manager.bindCommandBar(self.commandBar, ["file.new", "file.open", "file.save"])
        self.commandBar.addSeparator()
        self._manager.bindCommandBar(self.commandBar, ["edit.undo", "edit.find", "tools.run"])
        self.commandBar.addSeparator()
        self._manager.bindCommandBar(
            self.commandBar,
            ["view.grid", "align.left", "align.center", "file.export", "tools.debug"],
            hiddenCommandIds=["file.autosave", "help.about"],
        )

    def _openPalette(self):
        self.palette.openPalette(self)

    def _onBarWidthChanged(self, width: int):
        avail = max(220, self.barCard.width() - 24) if hasattr(self, "barCard") and self.barCard.width() > 60 else width
        effective_w = min(width, avail)
        self.commandBar.setFixedWidth(effective_w)
        self.commandBar.updateGeometry()
        if effective_w <= 440:
            mode = "窄屏图标"
        elif self.commandBar.overflowButtons():
            mode = "中屏溢出"
        else:
            mode = "宽屏图文"
        self.widthValueLabel.setText(f"{effective_w} px（{mode}）")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "widthSlider") and hasattr(self, "barCard"):
            avail = max(220, self.barCard.width() - 24)
            self.widthSlider.setMaximum(max(220, avail))
            self._onBarWidthChanged(min(self.widthSlider.value(), avail))

    def _toggleExportEnabled(self):
        act = self._manager.action("file.export")
        act.setEnabled(not act.isEnabled())
        self.toggleExportBtn.setText("禁用导出" if act.isEnabled() else "启用导出")

    def _toggleDebugVisible(self):
        act = self._manager.action("tools.debug")
        act.setVisible(not act.isVisible())
        self.toggleDebugBtn.setText("隐藏调试" if act.isVisible() else "显示调试")

    def _togglePaletteLanguage(self):
        next_lang = "en" if self.palette.language() == "zh" else "zh"
        self.palette.setLanguage(next_lang)
        self.langBtn.setText("面板语言：中" if next_lang == "zh" else "面板语言：EN")

    def _toggleTheme(self):
        from qfluentwidgets.common.config import isDarkTheme

        if isDarkTheme():
            setTheme(Theme.LIGHT)
            self.themeBtn.setText("切换深色")
        else:
            setTheme(Theme.DARK)
            self.themeBtn.setText("切换浅色")

    def _cycleDensity(self):
        order = [DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE]
        labels = {
            DensityMode.COMPACT: "密度：紧凑",
            DensityMode.STANDARD: "密度：标准",
            DensityMode.COMFORTABLE: "密度：宽松",
        }
        cur = designTokens.density()
        nxt = order[(order.index(cur) + 1) % len(order)]
        setDensity(nxt)
        self.densityBtn.setText(labels[nxt])
        self.commandBar.updateGeometry()

    def _updateRecentLabel(self, recent_ids):
        if not recent_ids:
            self.recentLabel.setText("最近使用：暂无")
            return
        names = [self._manager.registration(cid).text() for cid in recent_ids[:4] if self._manager.hasCommand(cid)]
        self.recentLabel.setText("最近使用：" + " → ".join(names))

    def _refreshCounterTable(self):
        regs = self._manager.commands(includeHidden=True, includeDisabled=True)
        self.table.setRowCount(len(regs))
        for row, reg in enumerate(regs):
            state_parts = []
            state_parts.append("显示" if reg.isVisible() else "隐藏")
            state_parts.append("可用" if reg.isEnabled() else "禁用")
            if reg.isCheckable():
                state_parts.append("已勾选" if reg.isChecked() else "未勾选")
            pin_text = f"{'固定' if reg.pinned else '普通'} / {reg.priority}"
            count = self._execCounts.get(reg.id, 0)
            for col, val in enumerate(
                (reg.id, reg.text(), reg.shortcutText() or "-", " / ".join(state_parts), pin_text, str(count))
            ):
                self.table.setItem(row, col, QTableWidgetItem(val))


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    setTheme(Theme.LIGHT)
    demo = CommandSystemDemo()
    demo.show()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        demo.close()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
