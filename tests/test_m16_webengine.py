# coding:utf-8
"""
M16 real QtWebEngineWidgets & WebConversationAdapter acceptance tests.

Runs real Chromium/WebEngine assertions inside an isolated subprocess so that
running ``unittest discover -s tests -p "test_m16_*.py"`` never pollutes
``sys.modules`` in ``tests/test_m16_ai.py`` (which verifies default imports do
not load ``QtWebEngine*``).

When ``PySide6.QtWebEngineWidgets`` is not installed (e.g. slim wheel), the
real-WebEngine tests are cleanly skipped with an explicit reason.

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m16_webengine.py -v
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _has_webengine() -> bool:
    for mod in (
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebChannel",
    ):
        if importlib.util.find_spec(mod) is None:
            return False
    return True


_REAL_WEBENGINE_SCRIPT = r"""
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

REPO_ROOT = sys.argv[1]
sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer, Qt
from PySide6.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv[:1])

from qfluentwidgets import Theme, setTheme, setThemeColor
from qfluentwidgets.components.chat_web.streaming_chat_view import (
    IMPORT_ERROR,
    WEBENGINE_AVAILABLE,
    StreamingChatView,
)
from qfluentwidgets.components.conversations import (
    ConversationCoordinator,
    MockEventReplayer,
    NativeConversationAdapter,
    RecordingHostAdapter,
    VirtualMessageList,
    WebConversationAdapter,
    buildSampleEvents,
)

assert WEBENGINE_AVAILABLE, f"WebEngine unavailable: {IMPORT_ERROR}"


def wait_ms(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def run_js(view, expr, timeout=5000):
    res = []
    loop = QEventLoop()
    view.page().runJavaScript(expr, lambda v: (res.append(v), loop.quit()))
    QTimer.singleShot(timeout, loop.quit)
    loop.exec()
    return res[0] if res else None


view = StreamingChatView()
view.resize(900, 680)
view.show()

ready = []
loop = QEventLoop()
view.pageReady.connect(lambda: (ready.append(True), loop.quit()))
QTimer.singleShot(12000, loop.quit)
loop.exec()
assert ready == [True], "StreamingChatView pageReady did not fire within 12s"

host = RecordingHostAdapter()
coord = ConversationCoordinator(host=host)
coord.createConversation("Web一致性", conversationId="C")
vlist = VirtualMessageList()
native = NativeConversationAdapter(coord, vlist)
web = WebConversationAdapter(coord, webView=view)
native.attach()
web.attach()

events = [dict(e, conversationId="C") for e in buildSampleEvents()]
MockEventReplayer(coord, events).replayAll()
vlist.flushUpdates()
wait_ms(400)

repo_text = coord.repository.getMessage("C", "m-a-1").content
assert native.renderedRawText("m-a-1") == repo_text
assert web.renderedRawText("m-a-1") == repo_text

js_info = json.loads(run_js(
    view,
    '''JSON.stringify((function() {
        var msgs = Array.from(document.querySelectorAll('.msg'));
        return {
            count: msgs.length,
            hasMarked: typeof window.marked === 'object' || typeof window.marked === 'function',
            hasHljs: typeof window.hljs === 'object',
            hasKatex: typeof window.katex === 'object',
            hasBridge: Boolean(window.bridge && typeof window.bridge.onCopy === 'function'),
            codeBlocks: document.querySelectorAll('.code-block').length,
            highlightedCode: document.querySelectorAll('.code-block code.hljs').length,
        };
    })())''',
) or "{}")
assert js_info.get("count") == 2, js_info
assert js_info.get("hasMarked") is True, js_info
assert js_info.get("hasHljs") is True, js_info
assert js_info.get("hasKatex") is True, js_info
assert js_info.get("hasBridge") is True, js_info
assert js_info.get("codeBlocks") == 1, js_info
assert js_info.get("highlightedCode") == 1, js_info

# QWebChannel round-trip: copy + regenerate action
copied = []
actions = []
view.copyRequested.connect(lambda mid, txt: copied.append((mid, txt)))
view.actionRequested.connect(lambda mid, act: actions.append((mid, act)))
clicked = json.loads(run_js(
    view,
    '''JSON.stringify((function(){
        var c = document.querySelector('.msg[data-id="m-a-1"] button[data-act="copy"]');
        var r = document.querySelector('.msg[data-id="m-a-1"] button[data-act="regenerate"]');
        if (c) c.click();
        if (r) r.click();
        return [Boolean(c), Boolean(r)];
    })())''',
) or "[]")
wait_ms(250)
assert clicked == [True, True], clicked
assert len(copied) == 1 and copied[0] == ("m-a-1", repo_text), copied
assert actions == [("m-a-1", "regenerate")], actions

# Theme toggle
view.setTheme(True, "#ff5500")
wait_ms(150)
assert run_js(view, 'document.documentElement.classList.contains("dark")') is True

# KaTeX inline formula rendering
view.appendMessage("assistant", "公式 $E=mc^2$", msg_id="m-math")
wait_ms(250)
katex_nodes = run_js(view, 'document.querySelectorAll(\'.msg[data-id="m-math"] .katex\').length')
assert katex_nodes == 1, katex_nodes

# Streaming chunks + syntax highlight after endStream + code-block copy bridge
sid = view.beginStream("assistant", msg_id="m-stream")
view.appendStream(sid, "第一段 ")
wait_ms(150)
mid_text = run_js(view, 'document.querySelector(\'.msg[data-id="m-stream"] .bubble\').innerText')
assert "第一段" in (mid_text or ""), mid_text
view.appendStream(sid, "\n\n```python\nx = 1\n```\n")
view.endStream(sid, show_actions=True)
wait_ms(250)
end_info = json.loads(run_js(
    view,
    '''JSON.stringify((function(){
        var m = document.querySelector('.msg[data-id="m-stream"]');
        return {
            streaming: m ? m.classList.contains('streaming') : null,
            highlightedCode: m ? m.querySelectorAll('.code-block code.hljs').length : 0,
            hasActions: m ? !m.querySelector('.actions').hidden : false,
        };
    })())''',
) or "{}")
assert end_info == {"streaming": False, "highlightedCode": 1, "hasActions": True}, end_info

code_copied = []
view.copyRequested.connect(lambda mid, txt: code_copied.append((mid, txt)))
run_js(view, 'var b = document.querySelector(\'.msg[data-id="m-stream"] button[data-copy-code]\'); if (b) b.click();')
wait_ms(200)
assert code_copied == [("m-stream", "x = 1\n")], code_copied

# Long code collapse / expand toggle
long_code = "```python\n" + "\n".join(f"v{i} = {i}" for i in range(25)) + "\n```\n"
view.appendMessage("assistant", long_code, msg_id="m-long-code")
wait_ms(200)
collapse_info = json.loads(run_js(
    view,
    '''JSON.stringify((function(){
        var m = document.querySelector('.msg[data-id="m-long-code"]');
        var wrap = m ? m.querySelector('.code-block') : null;
        var tgl = m ? m.querySelector('button[data-toggle-code]') : null;
        var before = wrap ? wrap.classList.contains('collapsed') : null;
        if (tgl) tgl.click();
        var after = wrap ? wrap.classList.contains('collapsed') : null;
        return { before: before, after: after, toggleText: tgl ? tgl.textContent : null };
    })())''',
) or "{}")
assert collapse_info == {"before": True, "after": False, "toggleText": "收起"}, collapse_info

# Stop + retry isolation through WebConversationAdapter on real WebEngine
req = coord.sendMessage("C", "测试停止重试", assistantMessageId="m-retry", attemptId="a1")
assert req is not None
coord.ingestEvent({"conversationId": "C", "messageId": "m-retry", "attemptId": "a1", "sequence": 1, "kind": "delta", "payload": {"text": "旧半句"}})
coord.requestStop("C")
coord.ingestEvent({"conversationId": "C", "messageId": "m-retry", "attemptId": "a1", "sequence": 2, "kind": "complete", "payload": {}})
wait_ms(200)
assert coord.retryMessage("C", "m-retry", attemptId="a2") is not None
coord.ingestEvent({"conversationId": "C", "messageId": "m-retry", "attemptId": "a1", "sequence": 3, "kind": "delta", "payload": {"text": "脏数据"}})
coord.ingestEvent({"conversationId": "C", "messageId": "m-retry", "attemptId": "a2", "sequence": 1, "kind": "delta", "payload": {"text": "重试成功内容"}})
coord.ingestEvent({"conversationId": "C", "messageId": "m-retry", "attemptId": "a2", "sequence": 2, "kind": "complete", "payload": {}})
wait_ms(300)
retry_dom_text = run_js(view, 'document.querySelector(\'.msg[data-id="m-retry"] .bubble\').innerText')
assert retry_dom_text == "重试成功内容", repr(retry_dom_text)
assert web.renderedRawText("m-retry") == "重试成功内容"
assert native.renderedRawText("m-retry") == "重试成功内容"

# Conversation switch & delete clear WebEngine DOM
coord.createConversation("空会话", conversationId="EMPTY", switchTo=True)
wait_ms(200)
assert run_js(view, 'document.querySelectorAll(".msg").length') == 0
coord.deleteConversation("EMPTY")
coord.deleteConversation("C")
wait_ms(200)
assert run_js(view, 'document.querySelectorAll(".msg").length') == 0

# Cleanup & destroy safety with subsequent theme updates
native.detach()
web.detach()
vlist.close()
coord.close()
view.close()
view.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
app.processEvents()

setTheme(Theme.DARK)
setThemeColor("#3366ff")
app.processEvents()
setTheme(Theme.LIGHT)
print("WEBENGINE_ACCEPTANCE_OK", json.dumps({"js": js_info, "collapse": collapse_info}, ensure_ascii=False))
"""


_FALLBACK_SCRIPT = r"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
REPO_ROOT = sys.argv[1]
sys.path.insert(0, REPO_ROOT)

# Simulate missing PySide6 WebEngine modules (slim wheel environment)
sys.modules["PySide6.QtWebEngineWidgets"] = None
sys.modules["PySide6.QtWebEngineCore"] = None
sys.modules["PySide6.QtWebChannel"] = None

from PySide6.QtWidgets import QApplication, QLabel
app = QApplication(sys.argv[:1])

from qfluentwidgets.components.chat_web.streaming_chat_view import (
    IMPORT_ERROR,
    WEBENGINE_AVAILABLE,
    StreamingChatView,
)
assert WEBENGINE_AVAILABLE is False
assert IMPORT_ERROR
view = StreamingChatView()
labels = view.findChildren(QLabel)
assert labels and "PySide6-Addons" in labels[0].text(), [l.text() for l in labels]
# Public methods remain safe no-ops without crashing
mid = view.beginStream("assistant", msg_id="fb1")
view.appendStream(mid, "text")
view.endStream(mid)
view.setTheme(True, "#0078d4")
view.clear()
view.close()
print("FALLBACK_OK")
"""


_LAZY_ADAPTER_SCRIPT = r"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")
REPO_ROOT = sys.argv[1]
sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv[:1])

from qfluentwidgets.components.conversations import (
    ConversationCoordinator,
    WebConversationAdapter,
)
assert "PySide6.QtWebEngineWidgets" not in sys.modules

coord = ConversationCoordinator()
adapter_no_web = WebConversationAdapter(coord, lazyCreateWebEngine=False)
assert adapter_no_web.webView() is None
assert "PySide6.QtWebEngineWidgets" not in sys.modules

adapter_web = WebConversationAdapter(coord, lazyCreateWebEngine=True)
assert "PySide6.QtWebEngineWidgets" in sys.modules
view = adapter_web.webView()
assert view is not None
view.close()
view.deleteLater()
app.processEvents()
coord.close()
print("LAZY_OK")
"""


class TestM16WebEngine(unittest.TestCase):
    def test_streaming_chat_view_missing_webengine_fallback(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO_ROOT
        env["QT_QPA_PLATFORM"] = "offscreen"
        proc = subprocess.run(
            [sys.executable, "-B", "-c", _FALLBACK_SCRIPT, REPO_ROOT],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("FALLBACK_OK", proc.stdout)

    @unittest.skipUnless(
        _has_webengine(),
        "PySide6 WebEngine (PySide6-Addons) not installed; skip real QtWebEngine acceptance",
    )
    def test_real_webengine_page_stream_js_bridge_and_retry(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO_ROOT
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --no-sandbox"
        proc = subprocess.run(
            [sys.executable, "-B", "-c", _REAL_WEBENGINE_SCRIPT, REPO_ROOT],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("WEBENGINE_ACCEPTANCE_OK", proc.stdout)

    @unittest.skipUnless(
        _has_webengine(),
        "PySide6 WebEngine (PySide6-Addons) not installed; skip lazy WebEngine adapter check",
    )
    def test_web_conversation_adapter_lazy_loads_webengine_only_on_demand(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO_ROOT
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --no-sandbox"
        proc = subprocess.run(
            [sys.executable, "-B", "-c", _LAZY_ADAPTER_SCRIPT, REPO_ROOT],
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("LAZY_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
