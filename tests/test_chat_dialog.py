# coding:utf-8
"""Fluent 对话气泡组件演示"""
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

from qfluentwidgets import (
    BodyLabel, ChatConversationView, ChatRole, PushButton,
    SubtitleLabel, Theme, isDarkTheme, setTheme,
)


SAMPLE_PYTHON = '''def greet(name: str) -> str:
    """返回问候语"""
    # 简单示例
    return f"Hello, {name}!"


if __name__ == "__main__":
    print(greet("Fluent"))
'''

SAMPLE_QSS = '''ChatBubble[role="assistant"] {
    background-color: rgb(242, 243, 245);
    border-radius: 8px;
}
'''

SAMPLE_JSON = '''{
  "role": "assistant",
  "segments": ["text", ["python", "code"]]
}
'''


class ChatDemoWindow(QWidget):
    """对话气泡演示窗口"""

    def __init__(self):
        super().__init__()
        self.setObjectName("ChatDemoWindow")
        self.setWindowTitle("Fluent Chat Conversation Demo")
        self.resize(780, 720)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._isDark = False

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(20, 16, 20, 16)
        self.vBoxLayout.setSpacing(12)

        header = QHBoxLayout()
        self.titleLabel = SubtitleLabel("对话气泡组件", self)
        self.themeButton = PushButton("切换深色主题", self)
        self.themeButton.clicked.connect(self.toggleTheme)
        self.clearButton = PushButton("清空会话", self)
        self.clearButton.clicked.connect(self.clearChat)
        header.addWidget(self.titleLabel)
        header.addStretch(1)
        header.addWidget(self.clearButton)
        header.addWidget(self.themeButton)
        self.vBoxLayout.addLayout(header)

        self.tipLabel = BodyLabel(
            "可嵌入的会话视图：时间戳、用户/助手气泡、代码块与操作栏", self)
        self.tipLabel.setTextColor(QColor(96, 96, 96), QColor(180, 180, 180))
        self.vBoxLayout.addWidget(self.tipLabel)

        self.chatView = ChatConversationView(self)
        self.vBoxLayout.addWidget(self.chatView, 1)

        self._applyWindowChrome()
        self._populateSample()

    def _applyWindowChrome(self):
        """窗口底色随主题切换，避免深色文字落在浅色窗体上"""
        if isDarkTheme():
            bg = QColor(32, 32, 32)
            self.setStyleSheet(
                "#ChatDemoWindow{background-color: rgb(32,32,32);}")
        else:
            bg = QColor(243, 243, 243)
            self.setStyleSheet(
                "#ChatDemoWindow{background-color: rgb(243,243,243);}")

        palette = self.palette()
        palette.setColor(QPalette.Window, bg)
        self.setPalette(palette)
        self.setAutoFillBackground(True)

    def _populateSample(self):
        self.chatView.addTimestamp("今天 14:32")

        self.chatView.addMessage(
            ChatRole.USER,
            "帮我写一个 Fluent 风格的对话气泡，要支持代码块和复制/编辑/删除。",
        )

        self.chatView.addMessage(
            ChatRole.ASSISTANT,
            [
                "可以。下面是一个精简实现思路：先定义角色与内容段，再用会话视图承载消息。",
                ("python", SAMPLE_PYTHON),
                "样式可用 QSS 区分用户/助手气泡：",
                ("qss", SAMPLE_QSS),
                "消息内容段也可以用 JSON 描述：",
                ("json", SAMPLE_JSON),
            ],
            show_actions=True,
        )

        for msg in self.chatView.messages():
            if msg.actionBar:
                msg.deleteClicked.connect(
                    lambda checked=False, m=msg: self._removeMessage(m))

    def _removeMessage(self, msg):
        if msg in self.chatView.messages():
            self.chatView.vBoxLayout.removeWidget(msg)
            self.chatView._messages.remove(msg)
            msg.deleteLater()

    def clearChat(self):
        self.chatView.clear()
        self._populateSample()

    def toggleTheme(self):
        self._isDark = not self._isDark
        setTheme(Theme.DARK if self._isDark else Theme.LIGHT)
        self.themeButton.setText("切换浅色主题" if self._isDark else "切换深色主题")
        self._applyWindowChrome()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = ChatDemoWindow()
    w.show()
    sys.exit(app.exec())
