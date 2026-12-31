# coding:utf-8
"""基于 QWebEngine 的流式对话视图"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ...common.config import qconfig
from ...common.style_sheet import isDarkTheme, themeColor
from .chat_bridge import ChatBridge

try:
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    WEBENGINE_AVAILABLE = True
    IMPORT_ERROR = ""
except ImportError as e:
    WEBENGINE_AVAILABLE = False
    IMPORT_ERROR = str(e)

    class QWebEngineView(QWidget):  # type: ignore
        pass

    class QWebChannel:  # type: ignore
        pass


_WEB_DIR = Path(__file__).resolve().parent / "web"


class StreamingChatView(QWebEngineView if WEBENGINE_AVAILABLE else QWidget):
    """单页 WebEngine 流式对话视图（可选依赖 PySide6 WebEngine）

    Parameters
    ----------
    parent:
        父控件
    """

    copyRequested = Signal(str, str)      # msg_id, text
    actionRequested = Signal(str, str)    # msg_id, action
    pageReady = Signal()
    scrollStateChanged = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("StreamingChatView")

        self._isLoaded = False
        self._pendingJs: list[str] = []
        self._streamBuffers: dict[str, str] = {}
        self._flushTimer = QTimer(self)
        self._flushTimer.setInterval(33)  # ~30fps 合并刷新
        self._flushTimer.setSingleShot(True)
        self._flushTimer.timeout.connect(self._flushStreams)
        self._dirtyStreams: set[str] = set()

        if not WEBENGINE_AVAILABLE:
            layout = QVBoxLayout(self)
            layout.addWidget(QLabel(
                f"需要安装 PySide6 WebEngine（PySide6-Addons）。\n{IMPORT_ERROR}",
                self,
            ))
            return

        self.bridge = ChatBridge(self)
        self.bridge.copyRequested.connect(self.copyRequested)
        self.bridge.actionRequested.connect(self.actionRequested)
        self.bridge.ready.connect(self._onJsReady)
        self.bridge.scrollStateChanged.connect(self.scrollStateChanged)

        self.channel = QWebChannel(self.page())
        self.page().setWebChannel(self.channel)
        self.channel.registerObject("bridge", self.bridge)

        settings = self.page().settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)

        self.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.loadFinished.connect(self._onLoadFinished)

        html_path = _WEB_DIR / "chat.html"
        self.setUrl(QUrl.fromLocalFile(str(html_path)))

        qconfig.themeChanged.connect(self._applyThemeFromConfig)
        qconfig.themeColorChanged.connect(self._applyThemeFromConfig)

    # ---------- 生命周期 ----------

    def _onLoadFinished(self, ok: bool):
        if not ok:
            print("StreamingChatView: 加载 chat.html 失败")
            return
        # 主题在 JS ready 后再推，避免 race

    def _onJsReady(self):
        self._isLoaded = True
        self._applyThemeFromConfig()
        for script in self._pendingJs:
            self.page().runJavaScript(script)
        self._pendingJs.clear()
        self.pageReady.emit()

    def _runJs(self, script: str):
        if not WEBENGINE_AVAILABLE:
            return
        if not self._isLoaded:
            self._pendingJs.append(script)
            return
        self.page().runJavaScript(script)

    def _call(self, func: str, *args):
        payload = ", ".join(json.dumps(a, ensure_ascii=False) for a in args)
        self._runJs(f"window.ChatAPI && window.ChatAPI.{func}({payload})")

    def _applyThemeFromConfig(self):
        accent = themeColor().name()
        self.setTheme(isDarkTheme(), accent)

    # ---------- 公共 API ----------

    def setTheme(self, dark: bool, accent: Optional[str] = None):
        """同步明暗主题与强调色到前端"""
        if accent is None:
            accent = themeColor().name()
        self._call("setTheme", bool(dark), accent)

    def setLanguage(self, language: str = "zh"):
        """同步界面文案语言（zh / en）到前端。"""
        lang = "en" if str(language or "").lower().startswith("en") else "zh"
        self._call("setLanguage", lang)

    def appendMessage(
        self,
        role: str,
        content_md: str = "",
        msg_id: Optional[str] = None,
        show_actions: bool = False,
    ) -> str:
        """追加一条完整消息（非流式）。返回 msg_id。"""
        mid = msg_id or str(uuid.uuid4())
        self._call("appendMessage", {
            "id": mid,
            "role": role,
            "content": content_md,
            "showActions": show_actions,
            "streaming": False,
        })
        return mid

    def beginStream(self, role: str = "assistant", msg_id: Optional[str] = None,
                    show_actions: bool = False) -> str:
        """开始一条流式消息，返回 msg_id。"""
        mid = msg_id or str(uuid.uuid4())
        self._streamBuffers[mid] = ""
        self._call("appendMessage", {
            "id": mid,
            "role": role,
            "content": "",
            "showActions": show_actions,
            "streaming": True,
        })
        return mid

    def appendStream(self, msg_id: str, delta: str):
        """追加流式增量（内部节流合并后刷新 DOM）。"""
        if msg_id not in self._streamBuffers:
            self._streamBuffers[msg_id] = ""
        self._streamBuffers[msg_id] += delta
        self._dirtyStreams.add(msg_id)
        if not self._flushTimer.isActive():
            self._flushTimer.start()

    def endStream(self, msg_id: str, show_actions: bool = True):
        """结束流式并做最终渲染。"""
        # 先冲刷剩余缓冲
        if msg_id in self._dirtyStreams or msg_id in self._streamBuffers:
            content = self._streamBuffers.get(msg_id, "")
            self._call("updateMessage", msg_id, content, False)
            self._dirtyStreams.discard(msg_id)
        self._streamBuffers.pop(msg_id, None)
        self._call("endStream", msg_id, show_actions)

    def clear(self):
        self._streamBuffers.clear()
        self._dirtyStreams.clear()
        self._flushTimer.stop()
        self._call("clear")

    def scrollToBottom(self, force: bool = False):
        self._call("scrollToBottom", force)

    def removeMessage(self, msg_id: str):
        self._streamBuffers.pop(msg_id, None)
        self._dirtyStreams.discard(msg_id)
        self._call("removeMessage", msg_id)

    @Slot()
    def _flushStreams(self):
        if not self._dirtyStreams:
            return
        dirty = list(self._dirtyStreams)
        self._dirtyStreams.clear()
        for mid in dirty:
            content = self._streamBuffers.get(mid, "")
            self._call("updateMessage", mid, content, True)
