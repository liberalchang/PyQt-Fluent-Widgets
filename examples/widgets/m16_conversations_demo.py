# coding:utf-8
"""
M16 AI 交互组件 2.0 离线组合示例（无需模型服务、无需网络、不加载 QWebEngine）。

运行方式（从仓库根目录执行）:
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/widgets/m16_conversations_demo.py
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

from qfluentwidgets import (
    PushButton,
    SemanticColor,
    Theme,
    colorToQss,
    designTokens,
    isDarkTheme,
    semanticColor,
    setTheme,
)
from qfluentwidgets.components.conversations import (
    AttachmentRef,
    ConversationCoordinator,
    ConversationWorkspace,
    InMemorySceneCitationBridge,
    InMemoryTaskCenterBridge,
    JsonFilePersistenceAdapter,
    MockEventReplayer,
    RecordingHostAdapter,
    loadEventsFromJson,
    populateLongConversation,
)


def _makeSamplePngBytes() -> bytes:
    img = QImage(32, 32, QImage.Format_RGB32)
    img.fill(QColor(0, 120, 212))
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


class M16ConversationsDemoWindow(QWidget):
    """演示 M16 多会话、模拟事件回放、虚拟化长列表、审批与 M14/M15 宿主桥接。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("M16 AI 交互组件 2.0 离线组合示例")
        self.resize(1180, 760)
        self.setObjectName("m16ConversationsDemo")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._tmpDir = tempfile.TemporaryDirectory(prefix="m16_demo_")
        self._snapshotPath = Path(self._tmpDir.name) / "conversations.json"

        self.taskBridge = InMemoryTaskCenterBridge()
        self.sceneBridge = InMemorySceneCitationBridge(projectOpen=True)
        self.sceneBridge.registerLayer(
            "scene-main",
            "layer-ground",
            revision=2,
            cameraState={"azimuth": 42, "elevation": 28, "distance": 12.5},
        )
        self.host = RecordingHostAdapter(
            taskBridge=self.taskBridge,
            sceneBridge=self.sceneBridge,
        )
        self.host.registerAttachmentBlob("att-img-1", _makeSamplePngBytes(), "image/png")

        self.coordinator = ConversationCoordinator(host=self.host)
        self.coordinator.repository.setPersistence(JsonFilePersistenceAdapter(self._snapshotPath))
        self.coordinator.createConversation("点云分析 A", conversationId="A")
        self.coordinator.createConversation("并发任务 B", conversationId="B", switchTo=False)

        self._replayer = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.replayBtn = PushButton("回放样例流 (A)", self)
        self.load100Btn = PushButton("加载 100 条长会话", self)
        self.load10kBtn = PushButton("加载 10,000 条长会话", self)
        self.toggleProjectBtn = PushButton("关闭模拟工程 (M15降级)", self)
        self.saveReloadBtn = PushButton("保存并重开快照", self)
        self.attachBtn = PushButton("添加内存附件", self)
        self.themeBtn = PushButton("切换深/浅主题", self)

        for btn in (
            self.replayBtn,
            self.load100Btn,
            self.load10kBtn,
            self.toggleProjectBtn,
            self.saveReloadBtn,
            self.attachBtn,
            self.themeBtn,
        ):
            bar.addWidget(btn)
        bar.addStretch(1)
        root.addLayout(bar)

        self.workspace = ConversationWorkspace(self.coordinator, parent=self)
        root.addWidget(self.workspace, 1)
        designTokens.subscribe(self, self._applyTheme)
        self._applyTheme()

        self.replayBtn.clicked.connect(self._onReplay)
        self.load100Btn.clicked.connect(lambda: self._loadLong(100))
        self.load10kBtn.clicked.connect(lambda: self._loadLong(10000))
        self.toggleProjectBtn.clicked.connect(self._onToggleProject)
        self.saveReloadBtn.clicked.connect(self._onSaveAndReload)
        self.attachBtn.clicked.connect(self._onAddAttachment)
        self.themeBtn.clicked.connect(self._onToggleTheme)

    def _onReplay(self):
        sample_path = Path(__file__).with_name("m16_sample_events.json")
        events = loadEventsFromJson(sample_path)
        self.workspace.switchConversation("A")
        self._replayer = MockEventReplayer(self.coordinator, events)
        self._replayer.play(intervalMs=45)

    def _loadLong(self, count: int):
        cid = f"long-{count}"
        rec = self.coordinator.repository.getConversation(cid)
        if rec is None:
            rec = self.coordinator.createConversation(f"长会话 {count}", conversationId=cid, switchTo=False)
        populateLongConversation(rec, count)
        self.workspace.switchConversation(cid)

    def _onToggleProject(self):
        opened = not self.sceneBridge.isAvailable()
        self.sceneBridge.setProjectOpen(opened)
        self.toggleProjectBtn.setText(
            "关闭模拟工程 (M15降级)" if opened else "重开模拟工程 (M15恢复)"
        )

    def _onSaveAndReload(self):
        self.coordinator.repository.saveToPersistence()
        self.coordinator.repository.loadFromPersistence(markHistoricalTools=True, resetActiveStreams=True)
        active = self.coordinator.activeConversation()
        if active is not None:
            self.workspace.adapter.renderConversation(active)
            self.workspace._refreshDetailsPanel()
            self.workspace._refreshSidebar()

    def _onAddAttachment(self):
        att = AttachmentRef(
            attachmentId="att-img-1",
            name="ground_preview.png",
            mimeType="image/png",
            sizeBytes=2048,
            hostRefId="mem://ground_preview",
            kind="image",
            previewText="内存示例预览图",
        )
        self.workspace.addDraftAttachment(att)

    def _applyTheme(self, *_args) -> None:
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.setStyleSheet(
            f"QWidget#m16ConversationsDemo {{ background-color: {bg}; color: {fg}; }}"
        )

    def _onToggleTheme(self):
        setTheme(Theme.LIGHT if isDarkTheme() else Theme.DARK)

    def closeEvent(self, event):
        if self._replayer is not None:
            self._replayer.stopPlayback()
        self.workspace.dispose()
        self._tmpDir.cleanup()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    win = M16ConversationsDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
