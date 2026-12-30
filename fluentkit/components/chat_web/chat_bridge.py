# coding:utf-8
"""Python ↔ JavaScript 桥接（QWebChannel）"""
from PySide6.QtCore import QObject, Signal, Slot


class ChatBridge(QObject):
    """前端通过 QWebChannel 回调到 Python 的桥对象"""

    copyRequested = Signal(str, str)       # msg_id, text
    actionRequested = Signal(str, str)     # msg_id, action
    ready = Signal()                       # 页面 JS 初始化完成
    scrollStateChanged = Signal(bool)      # stickToBottom

    @Slot()
    def onReady(self):
        self.ready.emit()

    @Slot(str, str)
    def onCopy(self, msg_id: str, text: str):
        self.copyRequested.emit(msg_id, text)

    @Slot(str, str)
    def onAction(self, msg_id: str, action: str):
        self.actionRequested.emit(msg_id, action)

    @Slot(bool)
    def onScrollState(self, stick_to_bottom: bool):
        self.scrollStateChanged.emit(stick_to_bottom)
