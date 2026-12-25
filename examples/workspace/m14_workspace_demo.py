# coding:utf-8
"""
M14 多文档与工作区组合示例（M14.3 / M14.4 B & D）

展示如何通过独立子包 `qfluentwidgets.components.workspace` 显式导入并与已有
`FluentDockHost`、`FluentDockWidget`、`CommandManager`、`ResponsiveCommandBar`、
`CommandPalette`、`MenuBar` 协作，不改动顶层导出和 Gallery 入口。

运行方式（请在当前源码根目录下执行）：
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m examples.workspace.m14_workspace_demo
"""
from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if __name__ == "__main__" and (_REPO_ROOT not in sys.path or sys.path[0] != _REPO_ROOT):
    if _REPO_ROOT in sys.path:
        sys.path.remove(_REPO_ROOT)
    sys.path.insert(0, _REPO_ROOT)

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CommandManager,
    CommandPalette,
    DensityMode,
    FluentDockHost,
    FluentDockWidget,
    FluentIcon,
    LineEdit,
    MenuBar,
    PlainTextEdit,
    PushButton,
    ResponsiveCommandBar,
    SemanticColor,
    StrongBodyLabel,
    Theme,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
    setDensity,
    setTheme,
)
from qfluentwidgets.components.workspace import (
    AutoHideDockManager,
    AutoHideSide,
    CloseDecision,
    DataViewSnapshot,
    DocumentRecord,
    DocumentSnapshot,
    DocumentTabView,
    LogConsole,
    LogLevel,
    NotificationCenter,
    NotificationLevel,
    TaskCenter,
    UndoRedoManager,
    WorkspaceManager,
)


class _SampleDocumentPage(QWidget):
    """示例多文档页：包含独立筛选词、草稿正文与撤销支持。"""

    def __init__(
        self,
        docId: str,
        initialText: str,
        initialFilter: str,
        onEdited,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.docId = docId
        self._suppress = False
        self._lastCommittedText = initialText

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        row = QHBoxLayout()
        row.addWidget(CaptionLabel("筛选条件：", self))
        self.filterEdit = LineEdit(self)
        self.filterEdit.setObjectName(f"filter_{docId}")
        self.filterEdit.setPlaceholderText("各文档筛选条件彼此隔离")
        self.filterEdit.setText(initialFilter)
        row.addWidget(self.filterEdit, 1)
        layout.addLayout(row)

        self.editor = PlainTextEdit(self)
        self.editor.setObjectName(f"editor_{docId}")
        self.editor.setPlainText(initialText)
        layout.addWidget(self.editor, 1)

        self.filterEdit.textChanged.connect(lambda _t: self._emitEdit(onEdited))
        self.editor.textChanged.connect(lambda: self._emitEdit(onEdited))

    def _emitEdit(self, onEdited):
        if self._suppress:
            return
        onEdited(self.docId, self)

    def setTextSilently(self, text: str):
        self._suppress = True
        try:
            self.editor.setPlainText(text)
            self._lastCommittedText = text
        finally:
            self._suppress = False

    def setFilterSilently(self, text: str):
        self._suppress = True
        try:
            self.filterEdit.setText(text)
        finally:
            self._suppress = False

    def currentDraft(self) -> dict:
        return {
            "text": self.editor.toPlainText(),
            "filter": self.filterEdit.text(),
        }

    def applyDraft(self, draft: dict):
        if "text" in draft:
            self.setTextSilently(str(draft["text"]))
        if "filter" in draft:
            self.setFilterSilently(str(draft["filter"]))


class WorkspaceDemoWindow(QWidget):
    """独立可运行的 M14 多文档与工作区组合示例窗口。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("m14WorkspaceDemo")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle("M14 多文档与工作区组合示例")
        self.resize(1200, 760)

        self._docSeq = 0
        self._commandExecCount = 0

        self.commandManager = CommandManager(self, maxRecent=8)
        self.undoManager = UndoRedoManager(self)
        self.dockHost = FluentDockHost(self)
        self.dockHost.setObjectName("demoDockHost")

        self.documentTabs = DocumentTabView(self.dockHost, interactiveClosePrompt=False)
        self.documentTabs.setDraftHandlers(
            capture=lambda rec: rec.widget.currentDraft()
            if isinstance(rec.widget, _SampleDocumentPage)
            else None,
            apply=lambda rec, draft: rec.widget.applyDraft(draft)
            if isinstance(rec.widget, _SampleDocumentPage)
            else None,
        )
        self.documentTabs.setSaveHandler(self._saveDocument)
        self.documentTabs.setCloseConfirmHandler(self._confirmCloseDirty)
        self.documentTabs.documentAddRequested.connect(self._createNewDocument)

        self.autoHideManager = AutoHideDockManager(
            centralWidget=self.documentTabs,
            parent=self.dockHost,
            dockHost=self.dockHost,
        )
        self.dockHost.setCentralWidget(self.autoHideManager)

        self.workspaceManager = WorkspaceManager(
            self.dockHost,
            documentTabs=self.documentTabs,
            commandManager=self.commandManager,
            undoManager=self.undoManager,
            autoHideManager=self.autoHideManager,
            window=self,
        )
        self.workspaceManager.setDocumentResolver(self._resolveDocument)

        self._buildDocks()
        self._buildUi()
        self._setupCommands()
        self._seedInitialData()

        self.dockHost.captureDefaultLayout()
        self.workspaceManager.savePreset("standard", "标准工作区")
        self.workspaceManager.refreshCommands()

        designTokens.subscribe(self, self._applyStyle)
        self._applyStyle()

    def _applyStyle(self, *_args):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        radius = designMetric("controlRadius", self, 4)

        self.setStyleSheet(
            f"""
            QWidget#m14WorkspaceDemo, QWidget#demoDockHost, QWidget#m14PropsWidget {{
                background-color: {bg};
                color: {fg};
            }}
            QWidget#m14TopBar {{
                background-color: {alt};
                border-bottom: 1px solid {border};
            }}
            QTabWidget#m14BottomTabs::pane {{
                background-color: {bg};
                border: 1px solid {border};
                top: -1px;
            }}
            QTabWidget#m14BottomTabs QTabBar::tab {{
                background-color: transparent;
                color: {sec};
                border: none;
                border-bottom: 2px solid transparent;
                padding: 5px 12px;
                margin-right: 2px;
            }}
            QTabWidget#m14BottomTabs QTabBar::tab:hover {{
                background-color: {hover};
                color: {fg};
            }}
            QTabWidget#m14BottomTabs QTabBar::tab:selected {{
                background-color: {surface};
                color: {fg};
                border-bottom: 2px solid {accent};
            }}
            QPlainTextEdit#outlinePanelEditor {{
                background-color: {surface};
                color: {fg};
                border: 1px solid {border};
                border-radius: {radius}px;
                padding: 6px;
            }}
            QDockWidget {{
                background-color: {alt};
                color: {fg};
            }}
            """
        )

    def _buildDocks(self):
        # 左侧自动隐藏大纲面板（Alt+1 展开，Esc 收起并还原焦点）
        outline = PlainTextEdit(self)
        outline.setObjectName("outlinePanelEditor")
        outline.setPlainText("项目大纲\n- 文档 A\n- 文档 B\n- 导出配置")
        self.autoHideManager.registerDock(
            "outline",
            "大纲",
            outline,
            side=AutoHideSide.LEFT,
            shortcut="Alt+1",
            popupSize=240,
            pinned=False,
        )

        # 右侧属性原生停靠面板
        prop_widget = QWidget(self.dockHost)
        prop_widget.setObjectName("m14PropsWidget")
        prop_widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        prop_layout = QVBoxLayout(prop_widget)
        prop_layout.setContentsMargins(10, 10, 10, 10)
        prop_layout.addWidget(StrongBodyLabel("工作区状态与属性", prop_widget))
        self.statusLabel = BodyLabel("就绪", prop_widget)
        self.statusLabel.setWordWrap(True)
        prop_layout.addWidget(self.statusLabel)
        prop_layout.addStretch(1)

        self.propsDock = FluentDockWidget(
            "属性",
            self.dockHost,
            objectName="dock_props",
            widget=prop_widget,
        )
        self.dockHost.addDock(self.propsDock, area=Qt.DockWidgetArea.RightDockWidgetArea)

        # 底部任务 / 日志 / 通知中心停靠面板
        bottom_tabs = QTabWidget(self.dockHost)
        bottom_tabs.setObjectName("m14BottomTabs")
        self.taskCenter = TaskCenter(bottom_tabs)
        self.logConsole = LogConsole(bottom_tabs, maxEntries=12)
        self.notificationCenter = NotificationCenter(bottom_tabs)
        bottom_tabs.addTab(self.taskCenter, "任务中心")
        bottom_tabs.addTab(self.logConsole, "日志控制台")
        bottom_tabs.addTab(self.notificationCenter, "通知中心")

        self.outputDock = FluentDockWidget(
            "工作台输出",
            self.dockHost,
            objectName="dock_output",
            widget=bottom_tabs,
        )
        self.dockHost.addDock(self.outputDock, area=Qt.DockWidgetArea.BottomDockWidgetArea)

    def _buildUi(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.menuBar = MenuBar(self)
        self.fileMenu = self.menuBar.addMenu("文件")
        self.editMenu = self.menuBar.addMenu("编辑")
        self.layoutMenu = self.menuBar.addMenu("布局")
        root.addWidget(self.menuBar)

        top_bar = QWidget(self)
        top_bar.setObjectName("m14TopBar")
        top_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bar_row = QHBoxLayout(top_bar)
        bar_row.setContentsMargins(8, 6, 8, 6)
        bar_row.setSpacing(8)
        self.commandBar = ResponsiveCommandBar(top_bar)
        self.commandBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        bar_row.addWidget(self.commandBar, 1)

        palette_btn = PushButton("命令面板 (Ctrl+K)", top_bar)
        palette_btn.clicked.connect(self.openCommandPalette)
        bar_row.addWidget(palette_btn)

        theme_btn = PushButton("切换深浅主题", top_bar)
        theme_btn.clicked.connect(self._toggleTheme)
        bar_row.addWidget(theme_btn)

        density_btn = PushButton("切换紧凑密度", top_bar)
        density_btn.clicked.connect(self._toggleDensity)
        bar_row.addWidget(density_btn)

        root.addWidget(top_bar)
        root.addWidget(self.dockHost, 1)

        self._paletteShortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._paletteShortcut.activated.connect(self.openCommandPalette)

    def _setupCommands(self):
        ids = self.workspaceManager.registerStandardCommands(
            includeDockToggles=True,
            savePresetCallback=lambda: self._saveCurrentPreset(),
        )
        # 演示三入口共享同一 QAction
        self.workspaceManager.bindCommandSurfaces(
            menu=self.fileMenu,
            commandBar=self.commandBar,
            hostWidget=self,
            commandIds=[
                WorkspaceManager.CMD_DOC_SAVE,
                WorkspaceManager.CMD_DOC_CLOSE,
                WorkspaceManager.CMD_EDIT_UNDO,
                WorkspaceManager.CMD_EDIT_REDO,
                WorkspaceManager.CMD_LAYOUT_SAVE_PRESET,
                WorkspaceManager.CMD_LAYOUT_RESET,
            ],
        )
        self.commandManager.bindMenu(
            self.editMenu,
            [WorkspaceManager.CMD_EDIT_UNDO, WorkspaceManager.CMD_EDIT_REDO],
        )
        layout_ids = [
            WorkspaceManager.CMD_LAYOUT_SAVE_PRESET,
            WorkspaceManager.CMD_LAYOUT_RESET,
        ] + [cid for cid in ids if cid.startswith("workspace.dock.toggle.")]
        self.commandManager.bindMenu(self.layoutMenu, layout_ids)

        self.commandManager.commandExecuted.connect(self._onCommandExecuted)
        self.palette = CommandPalette(self.commandManager, self)

    def _seedInitialData(self):
        self._openSampleDoc("doc-a", "文档 A（设计稿）", "需求条目 1\n需求条目 2", "status:active")
        self._openSampleDoc("doc-b", "文档 B（日志分析）", "扫描结果 100 条", "level:warning")
        self.documentTabs.activateDocument("doc-a")

        self.taskCenter.startTask(
            "模拟索引重建",
            progress=45,
            message="正在索引示例工作区文档...",
            cancelHandler=lambda: self.logConsole.warning("任务已取消", source="TaskCenter"),
            retryHandler=lambda entry: self.logConsole.info(
                f"正在第 {entry.attempt} 次重试：{entry.title}", source="TaskCenter"
            ),
        )
        for i in range(1, 15):
            self.logConsole.info(f"初始化日志条目 #{i}", source="Workspace")
        self.notificationCenter.notify(
            "工作区已就绪",
            "已加载默认预设与双文档示例。",
            NotificationLevel.INFO,
            dedupKey="workspace.ready",
        )
        self.notificationCenter.notify(
            "重复提醒演示",
            "相同 dedupKey 的通知会自动聚合计数。",
            NotificationLevel.WARNING,
            dedupKey="demo.dup",
        )
        self.notificationCenter.notify(
            "重复提醒演示",
            "相同 dedupKey 的通知会自动聚合计数。",
            NotificationLevel.WARNING,
            dedupKey="demo.dup",
        )

    def _openSampleDoc(self, docId: str, title: str, text: str, filterText: str):
        page = _SampleDocumentPage(docId, text, filterText, self._onDocEdited, self.documentTabs)
        dv = DataViewSnapshot(documentId=docId, query={"filter": filterText})
        self.documentTabs.openDocument(
            docId,
            page,
            title,
            docType="sample_note",
            activate=True,
            dataView=dv,
        )

    def _createNewDocument(self):
        self._docSeq += 1
        did = f"doc-new-{self._docSeq}"
        self._openSampleDoc(did, f"新建文档 {self._docSeq}", "", "")

    def _resolveDocument(self, dsnap: DocumentSnapshot) -> Optional[QWidget]:
        draft = dsnap.draft or {}
        return _SampleDocumentPage(
            dsnap.documentId,
            str(draft.get("text", "")),
            str(draft.get("filter", "")),
            self._onDocEdited,
            self.documentTabs,
        )

    def _onDocEdited(self, docId: str, page: _SampleDocumentPage):
        old_text = page._lastCommittedText
        new_text = page.editor.toPlainText()
        if new_text != old_text:
            page._lastCommittedText = new_text
            self.undoManager.record(
                "编辑正文",
                undoFn=lambda p=page, t=old_text: p.setTextSilently(t),
                redoFn=lambda p=page, t=new_text: p.setTextSilently(t),
                documentId=docId,
                mergeId=f"edit:{docId}",
            )
        self.documentTabs.setDocumentDirty(docId, True)
        self.documentTabs.setDocumentDraft(docId, page.currentDraft())
        self.statusLabel.setText(f"文档 {docId} 存在未保存更改")

    def _saveDocument(self, rec: DocumentRecord) -> bool:
        self.logConsole.info(f"已保存文档：{rec.title}", source="Document")
        self.notificationCenter.notify(
            "保存成功",
            f"已保存 {rec.title}",
            NotificationLevel.SUCCESS,
            dedupKey=f"save:{rec.documentId}",
        )
        self.statusLabel.setText(f"已保存：{rec.title}")
        return True

    def _confirmCloseDirty(self, rec: DocumentRecord) -> CloseDecision:
        self.logConsole.warning(f"关闭脏文档默认保留（示例保护草稿）：{rec.title}", source="Document")
        return CloseDecision.CANCEL

    def _saveCurrentPreset(self):
        self.workspaceManager.savePreset("standard", "标准工作区")
        self.logConsole.info("已保存预设：standard", source="Workspace")
        self.statusLabel.setText("已保存当前工作区预设")

    def _onCommandExecuted(self, commandId: str):
        self._commandExecCount += 1
        self.logConsole.debug(f"执行命令：{commandId}", source="Command")

    def openCommandPalette(self):
        self.palette.openPalette(self)

    def _toggleTheme(self):
        from qfluentwidgets.common.config import qconfig

        next_theme = Theme.LIGHT if qconfig.theme == Theme.DARK else Theme.DARK
        setTheme(next_theme)

    def _toggleDensity(self):
        from qfluentwidgets.common.design_tokens import density

        next_density = (
            DensityMode.COMPACT
            if density() != DensityMode.COMPACT
            else DensityMode.STANDARD
        )
        setDensity(next_density)


def main():
    app = QApplication(sys.argv)
    win = WorkspaceDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
