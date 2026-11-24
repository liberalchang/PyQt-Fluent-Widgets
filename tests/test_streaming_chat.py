# coding:utf-8
"""StreamingChatView 演示：流式 Markdown / 公式 / 代码高亮"""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from qfluentwidgets import (  # noqa: E402
    BodyLabel, LineEdit, PushButton, SubtitleLabel, Theme, setTheme,
)
from qfluentwidgets.components.chat_web import StreamingChatView  # noqa: E402


STREAM_CHUNKS = [
    "下面是一段 **流式** 回答。\n\n",
    "行内公式 $E=mc^2$，块级公式：\n\n",
    "$$\n",
    "\\int_0^1 x^2\\,dx = \\frac{1}{3}\n",
    "$$\n\n",
    "以及一段 Python 代码：\n\n",
    "```python\n",
    "def greet(name: str) -> str:\n",
    "    return f\"Hello, {name}!\"\n",
    "\n",
    "print(greet(\"Fluent\"))\n",
    "```\n",
]


class StreamingChatDemo(QWidget):
    """流式对话演示窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("StreamingChatView Demo")
        self.resize(860, 720)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self.vBox = QVBoxLayout(self)
        self.vBox.setContentsMargins(16, 14, 16, 14)
        self.vBox.setSpacing(10)

        header = QHBoxLayout()
        self.title = SubtitleLabel("流式对话（WebEngine）", self)
        self.themeBtn = PushButton("切换深色主题", self)
        self.themeBtn.clicked.connect(self.toggleTheme)
        self.streamBtn = PushButton("模拟流式回复", self)
        self.streamBtn.clicked.connect(self.simulateStream)
        self.fillBtn = PushButton("填充 200 条", self)
        self.fillBtn.clicked.connect(self.fillBulk)
        self.clearBtn = PushButton("清空", self)
        self.clearBtn.clicked.connect(self.clearChat)
        header.addWidget(self.title)
        header.addStretch(1)
        header.addWidget(self.clearBtn)
        header.addWidget(self.fillBtn)
        header.addWidget(self.streamBtn)
        header.addWidget(self.themeBtn)
        self.vBox.addLayout(header)

        tip = BodyLabel(
            "流式 Markdown / KaTeX / 代码高亮 · 离屏虚拟挂载 · 长代码折叠", self)
        tip.setTextColor(QColor(96, 96, 96), QColor(180, 180, 180))
        self.vBox.addWidget(tip)

        self.chat = StreamingChatView(self)
        self.chat.copyRequested.connect(lambda mid, t: print(f"[copy] {mid}: {t[:80]}"))
        self.chat.actionRequested.connect(lambda mid, a: print(f"[action] {mid}: {a}"))
        self.chat.pageReady.connect(self._onReady)
        self.vBox.addWidget(self.chat, 1)

        row = QHBoxLayout()
        self.input = LineEdit(self)
        self.input.setPlaceholderText("输入消息后回车或点击发送…")
        self.input.returnPressed.connect(self.sendUser)
        self.sendBtn = PushButton("发送", self)
        self.sendBtn.clicked.connect(self.sendUser)
        row.addWidget(self.input, 1)
        row.addWidget(self.sendBtn)
        self.vBox.addLayout(row)

        self._dark = False
        self._streamId = None
        self._chunkIndex = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pumpChunk)
        self.setObjectName("StreamingChatDemo")
        self._applyChrome()

    def _onReady(self):
        self.chat.appendMessage(
            "assistant",
            "你好！我是 **StreamingChatView**。\n\n"
            "试试点击「模拟流式回复」，或自己发一条消息。",
            show_actions=True,
        )

    def sendUser(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.chat.appendMessage("user", text)
        # 简易回声流式
        self._streamId = self.chat.beginStream("assistant")
        self._echo = f"收到：{text}\n\n这是回声流式输出。"
        self._chunkIndex = 0
        self._chunks = [self._echo[i:i + 2] for i in range(0, len(self._echo), 2)]
        self._timer.start(28)

    def simulateStream(self):
        if self._timer.isActive():
            return
        self.chat.appendMessage("user", "请演示公式和代码高亮")
        self._streamId = self.chat.beginStream("assistant")
        self._chunks = list(STREAM_CHUNKS)
        self._chunkIndex = 0
        self._timer.start(80)

    def _pumpChunk(self):
        if self._chunkIndex >= len(self._chunks):
            self._timer.stop()
            if self._streamId:
                self.chat.endStream(self._streamId, show_actions=True)
                self._streamId = None
            return
        self.chat.appendStream(self._streamId, self._chunks[self._chunkIndex])
        self._chunkIndex += 1

    def fillBulk(self):
        """批量填充以验证虚拟挂载滚动性能"""
        long_code = "```python\n" + "\n".join(
            f"print({i})" for i in range(30)
        ) + "\n```\n"
        for i in range(200):
            role = "user" if i % 2 == 0 else "assistant"
            if i % 17 == 0 and role == "assistant":
                content = (
                    f"#{i} 公式 $x_{{{i}}}$\n\n" + long_code
                )
            else:
                content = f"**消息 {i}**：虚拟挂载占位测试内容。"
            self.chat.appendMessage(role, content, show_actions=(role == "assistant"))
        self.chat.scrollToBottom(True)

    def clearChat(self):
        self._timer.stop()
        self._streamId = None
        self.chat.clear()
        self._onReady()

    def toggleTheme(self):
        self._dark = not self._dark
        setTheme(Theme.DARK if self._dark else Theme.LIGHT)
        self.themeBtn.setText("切换浅色主题" if self._dark else "切换深色主题")
        self._applyChrome()

    def _applyChrome(self):
        if self._dark:
            self.setStyleSheet("StreamingChatDemo, QWidget { background: #202020; }")
        else:
            self.setStyleSheet("StreamingChatDemo, QWidget { background: #f3f3f3; }")


if __name__ == "__main__":
    # WebEngine / 部分 GPU 环境需要
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    w = StreamingChatDemo()
    w.show()
    sys.exit(app.exec())
