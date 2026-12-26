# coding:utf-8
"""
M16 AI 交互组件 2.0 regression tests (offscreen, stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m16_ai.py -v
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QCoreApplication, QEvent, QIODevice, Qt
from PySide6.QtGui import QAccessible, QColor, QImage, QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import qfluentwidgets as q
from qfluentwidgets import (
    AssistantPanel,
    DensityMode,
    SendShortcutMode,
    Theme,
    resetDesignTokens,
    setDensity,
    setTheme,
)
from qfluentwidgets.components.conversations import (
    ApprovalRecord,
    AttachmentRef,
    AttemptStatus,
    ConversationCoordinator,
    ConversationMessage,
    ConversationRecord,
    ConversationRepository,
    ConversationState,
    ConversationWorkspace,
    EditableApprovalCard,
    EventKind,
    ExtendedToolCallCard,
    IngestStatus,
    InMemorySceneCitationBridge,
    InMemoryTaskCenterBridge,
    JsonFilePersistenceAdapter,
    MessageRole,
    MockEventReplayer,
    NativeConversationAdapter,
    RecordingHostAdapter,
    SAMPLE_DIFF,
    SceneCitationList,
    SceneCitationRef,
    ScrollAnchor,
    SingleSessionFallbackAdapter,
    StreamEvent,
    StreamingMarkdownParser,
    ToolCallRecord,
    VirtualMessageList,
    WebConversationAdapter,
    buildSampleEvents,
    highlightCodeToHtml,
    loadEventsFromJson,
    populateLongConversation,
)


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


def _make_png_bytes() -> bytes:
    img = QImage(16, 16, QImage.Format_RGB32)
    img.fill(QColor(30, 120, 220))
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


class _FakeClock:
    def __init__(self, start: float = 100.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _MockWebView:
    """Lightweight sink matching StreamingChatView API without WebEngine."""

    def __init__(self):
        self.messages: dict[str, str] = {}
        self.order: list[str] = []
        self.streaming: set[str] = set()
        self.ended: list[str] = []

    def clear(self):
        self.messages.clear()
        self.order.clear()
        self.streaming.clear()
        self.ended.clear()

    def appendMessage(self, role: str, content_md: str = "", msg_id: str | None = None, show_actions: bool = False) -> str:
        mid = msg_id or f"m-{len(self.order)}"
        self.messages[mid] = content_md
        if mid not in self.order:
            self.order.append(mid)
        return mid

    def beginStream(self, role: str = "assistant", msg_id: str | None = None, show_actions: bool = False) -> str:
        mid = msg_id or f"m-{len(self.order)}"
        self.messages[mid] = ""
        self.streaming.add(mid)
        if mid not in self.order:
            self.order.append(mid)
        return mid

    def appendStream(self, msg_id: str, delta: str):
        self.messages[msg_id] = self.messages.get(msg_id, "") + delta

    def endStream(self, msg_id: str, show_actions: bool = True):
        self.streaming.discard(msg_id)
        self.ended.append(msg_id)

    def removeMessage(self, msg_id: str):
        self.messages.pop(msg_id, None)
        self.streaming.discard(msg_id)
        if msg_id in self.order:
            self.order.remove(msg_id)


class TestM16AI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    # ------------------------------------------------------------------
    # Isolation, no global export pollution, no WebEngine import
    # ------------------------------------------------------------------
    def test_explicit_import_and_no_webengine_or_global_export(self):
        for name in ("ConversationWorkspace", "ConversationCoordinator", "VirtualMessageList"):
            self.assertFalse(hasattr(q, name), f"{name} should not be exported globally")
        self.assertNotIn("PySide6.QtWebEngineWidgets", sys.modules)
        self.assertNotIn("PySide6.QtWebEngineCore", sys.modules)

        # Verify in a fresh subprocess importing only the subpackage
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO_ROOT
        env["QT_QPA_PLATFORM"] = "offscreen"
        code = (
            "import sys; "
            "import qfluentwidgets.components.conversations as m; "
            "assert 'PySide6.QtWebEngineWidgets' not in sys.modules; "
            "assert 'PySide6.QtWebEngineCore' not in sys.modules; "
            "assert hasattr(m, 'ConversationWorkspace')"
        )
        proc = subprocess.run([sys.executable, "-B", "-c", code], env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    # ------------------------------------------------------------------
    # Batch A: Key path, interleaving, dedup, gap, stop timeout, retry, delete
    # ------------------------------------------------------------------
    def test_key_path_interleaved_stop_retry_and_late_completion(self):
        host = RecordingHostAdapter(taskBridge=InMemoryTaskCenterBridge())
        coord = ConversationCoordinator(host=host)
        view_notes = []
        coord.subscribeView(view_notes.append)

        coord.createConversation("A", conversationId="A")
        req_a = coord.sendMessage("A", "问题A", assistantMessageId="mA", attemptId="a1")
        self.assertIsNotNone(req_a)

        coord.createConversation("B", conversationId="B", switchTo=True)
        req_b1 = coord.sendMessage("B", "问题B", assistantMessageId="mB", attemptId="b1")
        self.assertIsNotNone(req_b1)

        # Background delta for A updates A silently without leaking to view listener for B
        before_view = len(view_notes)
        res_a1 = coord.ingestEvent({
            "conversationId": "A", "messageId": "mA", "attemptId": "a1",
            "sequence": 1, "kind": "delta", "payload": {"text": "A第一段-"},
        })
        res_a2 = coord.ingestEvent({
            "conversationId": "A", "messageId": "mA", "attemptId": "a1",
            "sequence": 2, "kind": "delta", "payload": {"text": "A第二段"},
        })
        dup_a2 = coord.ingestEvent({
            "conversationId": "A", "messageId": "mA", "attemptId": "a1",
            "sequence": 2, "kind": "delta", "payload": {"text": "A重复"},
        })
        self.assertEqual(res_a1.status, IngestStatus.APPLIED)
        self.assertEqual(res_a2.status, IngestStatus.APPLIED)
        self.assertEqual(dup_a2.status, IngestStatus.DUPLICATE)
        self.assertEqual(len(view_notes), before_view)

        # Stop B -> late delta ignored -> late complete settles as STOPPED
        coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b1",
            "sequence": 1, "kind": "delta", "payload": {"text": "B旧半句"},
        })
        self.assertTrue(coord.requestStop("B"))
        self.assertFalse(coord.requestStop("B"))  # only one stop request sent
        self.assertEqual(len(host.stopRequests), 1)
        self.assertEqual(coord.repository.getConversation("B").state, ConversationState.STOPPING)

        ignored = coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b1",
            "sequence": 2, "kind": "delta", "payload": {"text": "不应该出现"},
        })
        self.assertEqual(ignored.status, IngestStatus.STOPPING_IGNORED)

        late_done = coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b1",
            "sequence": 3, "kind": "complete", "payload": {},
        })
        self.assertEqual(late_done.status, IngestStatus.APPLIED)
        msg_b = coord.repository.getMessage("B", "mB")
        self.assertEqual(msg_b.status, "stopped")
        self.assertEqual(msg_b.content, "B旧半句")
        self.assertEqual(coord.repository.getConversation("B").state, ConversationState.IDLE)

        # Retry B: same message, new attempt, no duplicate user message
        user_count_before = sum(1 for m in coord.repository.getMessages("B") if m.role == MessageRole.USER)
        req_b2 = coord.retryMessage("B", "mB", attemptId="b2")
        self.assertIsNotNone(req_b2)
        user_count_after = sum(1 for m in coord.repository.getMessages("B") if m.role == MessageRole.USER)
        self.assertEqual(user_count_after, user_count_before)

        # Late success from old attempt b1 MUST be rejected
        stale = coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b1",
            "sequence": 4, "kind": "complete", "payload": {"text": "旧尝试覆盖"},
        })
        self.assertEqual(stale.status, IngestStatus.STALE_ATTEMPT)

        coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b2",
            "sequence": 1, "kind": "delta", "payload": {"text": "B重试成功"},
        })
        coord.ingestEvent({
            "conversationId": "B", "messageId": "mB", "attemptId": "b2",
            "sequence": 2, "kind": "complete", "payload": {},
        })
        self.assertEqual(msg_b.content, "B重试成功")
        self.assertEqual(msg_b.status, "done")
        self.assertEqual(msg_b.attempts["b1"].status, AttemptStatus.STOPPED)
        self.assertEqual(msg_b.attempts["b2"].status, AttemptStatus.DONE)

        # Switch back to A and verify intact raw text
        coord.switchConversation("A")
        msg_a = coord.repository.getMessage("A", "mA")
        self.assertEqual(msg_a.content, "A第一段-A第二段")
        coord.close()

    def test_bounded_gap_buffering_and_replay_request(self):
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host, gapWindowSize=3, maxBufferedEvents=4)
        coord.createConversation("A", conversationId="A")
        coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 1, "kind": "delta", "payload": {"text": "1-"}})

        # Out-of-order within window (seq 3 before seq 2) gets buffered and drained
        r3 = coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 3, "kind": "delta", "payload": {"text": "3"}})
        self.assertEqual(r3.status, IngestStatus.BUFFERED)
        self.assertEqual(coord.repository.getMessage("A", "m1").content, "1-")

        r2 = coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 2, "kind": "delta", "payload": {"text": "2-"}})
        self.assertEqual(r2.status, IngestStatus.APPLIED)
        self.assertEqual(r2.drainedCount, 1)
        self.assertEqual(coord.repository.getMessage("A", "m1").content, "1-2-3")

        # Gap exceeding window triggers exactly one replay request
        r10 = coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 10, "kind": "delta", "payload": {"text": "10"}})
        r11 = coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 11, "kind": "delta", "payload": {"text": "11"}})
        self.assertEqual(r10.status, IngestStatus.GAP_DETECTED)
        self.assertTrue(r10.replayRequested)
        self.assertEqual(r11.status, IngestStatus.GAP_DETECTED)
        self.assertFalse(r11.replayRequested)
        self.assertEqual(len(host.replayRequests), 1)
        self.assertEqual((host.replayRequests[0].fromSequence, host.replayRequests[0].toSequence), (4, 9))
        coord.close()

    def test_stop_timeout_detach_delete_tombstone_and_close(self):
        clock = _FakeClock()
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host, stopTimeoutSec=2.0, clock=clock)
        timeouts = []
        coord.subscribeAll(lambda n: timeouts.append(n) if n.kind == "stop_timeout" else None)

        coord.createConversation("T", conversationId="T")
        coord.sendMessage("T", "长任务", assistantMessageId="mT", attemptId="t1")
        coord.requestStop("T")
        clock.advance(1.5)
        self.assertEqual(coord.checkStopTimeouts(), [])
        clock.advance(1.0)
        self.assertEqual(len(coord.checkStopTimeouts()), 1)
        self.assertEqual(len(timeouts), 1)
        self.assertTrue(coord.forceDetachStop("T"))
        self.assertEqual(coord.repository.getConversation("T").state, ConversationState.IDLE)

        # Delete conversation during streaming invalidates generation and blocks resurrection
        coord.createConversation("Del", conversationId="D")
        coord.sendMessage("D", "即将删除", assistantMessageId="mD", attemptId="d1")
        self.assertTrue(coord.deleteConversation("D"))
        after_del = coord.ingestEvent({
            "conversationId": "D", "messageId": "mD", "attemptId": "d1",
            "sequence": 1, "kind": "delta", "payload": {"text": "不应复活"},
        })
        self.assertEqual(after_del.status, IngestStatus.DELETED_CONVERSATION)
        self.assertIsNone(coord.repository.getConversation("D"))

        # Close sends stop for still-streaming conversations and clears listeners
        coord.createConversation("Live", conversationId="L")
        coord.sendMessage("L", "退出时停止", assistantMessageId="mL", attemptId="l1")
        stops_before = len(host.stopRequests)
        coord.close()
        self.assertEqual(len(host.stopRequests), stops_before + 1)

    def test_sample_json_replay(self):
        sample_path = Path(REPO_ROOT) / "examples" / "widgets" / "m16_sample_events.json"
        self.assertTrue(sample_path.exists())
        events = loadEventsFromJson(sample_path)
        coord = ConversationCoordinator(host=RecordingHostAdapter())
        coord.createConversation("A", conversationId="A")
        rep = MockEventReplayer(coord, events)
        results = rep.replayAll()
        self.assertTrue(all(r.status == IngestStatus.APPLIED for r in results))
        msg = coord.repository.getMessage("A", "m-a-1")
        self.assertIsNotNone(msg)
        self.assertIn("def filter_points", msg.content)
        self.assertEqual(len(msg.toolCalls), 1)
        self.assertEqual(len(msg.approvals), 1)
        self.assertEqual(len(msg.citations), 2)
        self.assertEqual(len(msg.attachments), 1)
        coord.close()

    # ------------------------------------------------------------------
    # Batch B: Streaming Markdown cache & 100 vs 10,000 virtualization
    # ------------------------------------------------------------------
    def test_streaming_markdown_cache_unclosed_fence_and_raw_copy(self):
        parser = StreamingMarkdownParser()
        fence = "```"
        raw_stream_1 = f"# 标题\n\n第一段 [1]\n\n{fence}python\ndef add(a, b):\n    return a + b"
        blocks1 = parser.parse(raw_stream_1, citationIndices=(1,), highlightCode=False)
        self.assertEqual(blocks1[0].kind.value, "heading")
        self.assertFalse(blocks1[-1].closed)
        self.assertEqual(blocks1[-1].language, "python")
        self.assertEqual(parser.rawText(), raw_stream_1)

        raw_stream_2 = raw_stream_1 + f"\n{fence}\n\n尾段"
        blocks2 = parser.parse(raw_stream_2, citationIndices=(1,), highlightCode=False)
        stats = parser.cacheStats()
        self.assertGreaterEqual(stats["hits"], 2)  # heading + paragraph reused from cache
        self.assertTrue(blocks2[2].closed)
        self.assertEqual(blocks2[2].rawText, "def add(a, b):\n    return a + b")

        # Finalize reconciles and lazy highlighter formats code without altering rawText
        final_blocks = parser.finalize(raw_stream_2, citationIndices=(1,), highlightCode=True)
        self.assertIn("font-weight:600", final_blocks[2].html)
        self.assertEqual(final_blocks[2].rawText, "def add(a, b):\n    return a + b")
        self.assertIn("<span", highlightCodeToHtml("def f():\n    return 1", "python", dark=True))

    def test_virtual_list_100_vs_10000_bounded_pool_and_anchor(self):
        vlist = VirtualMessageList(overscan=2)
        vlist.resize(720, 480)
        vlist.show()
        _flush()

        c100 = ConversationRecord("c100")
        populateLongConversation(c100, 100)
        t0 = time.perf_counter()
        vlist.setMessages(c100.messages)
        _flush()
        ms_100 = (time.perf_counter() - t0) * 1000.0
        active_100 = vlist.activeRowCount()
        pool_100 = vlist.poolSize()

        c10k = ConversationRecord("c10k")
        populateLongConversation(c10k, 10000)
        t1 = time.perf_counter()
        vlist.setMessages(c10k.messages)
        _flush()
        ms_10k = (time.perf_counter() - t1) * 1000.0
        active_10k = vlist.activeRowCount()
        pool_10k = vlist.poolSize()

        print(
            f"\n[M16 VirtualList] 100 msgs: {ms_100:.1f}ms active={active_100} pool={pool_100} | "
            f"10k msgs: {ms_10k:.1f}ms active={active_10k} pool={pool_10k}"
        )
        self.assertLess(active_10k, 40)
        self.assertLess(pool_10k, 45)

        # Scroll to middle -> verify anchor preservation & back-to-bottom button
        vlist.scrollToIndex(5000, 10)
        _flush()
        self.assertFalse(vlist.isFollowingBottom())
        self.assertTrue(vlist.bottomBar.isVisible())
        anchor = vlist.captureAnchor()
        self.assertTrue(anchor.messageId.startswith("msg-0500"))

        # Streaming append while scrolled up must NOT force jump to bottom
        vlist.appendMessage(ConversationMessage("msg-tail", "c10k", MessageRole.ASSISTANT, "new tail"))
        vlist.flushUpdates()
        _flush()
        self.assertFalse(vlist.isFollowingBottom())

        # Verify raw text fidelity for copy (keeps exact indentation & newlines)
        raw_code_msg = vlist.rawTextAt(1)
        self.assertIn("    # 保留原始缩进与换行\n    return len(items) + 1", raw_code_msg)

        # Unbind invalidates async token on row recycle
        row = next(iter(vlist._activeRows.values()))
        tok_before = row.asyncToken()
        row.unbind()
        self.assertGreater(row.asyncToken(), tok_before)
        self.assertEqual(row.messageId(), "")

        # Clicking back to bottom resumes follow
        vlist.scrollToBottomButton.click()
        _flush()
        self.assertTrue(vlist.isFollowingBottom())
        self.assertFalse(vlist.bottomBar.isVisible())
        vlist.close()

    # ------------------------------------------------------------------
    # Batch C: Tool progress, editable approval dedup/revision, citations, attachments
    # ------------------------------------------------------------------
    def test_approval_dedup_revision_supersede_and_draft_edit(self):
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host)
        coord.createConversation("A", conversationId="A")
        coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 1, "kind": "approval_request", "payload": {
            "approvalId": "ap1", "revision": 1, "title": "修改配置", "riskLevel": "high", "diffText": SAMPLE_DIFF,
        }})

        ap_r1 = coord.repository.findApproval("A", "ap1", 1)
        card = EditableApprovalCard(ap_r1)
        emissions = []
        card.decisionSubmitted.connect(lambda *args: emissions.append(args))

        # Previewing, switching tabs, copying, editing draft do NOT submit
        card.setViewIndex(1)
        card.draftEdit.setPlainText(SAMPLE_DIFF + "\n# edited draft\n")
        card.setViewIndex(2)
        copied = card.copyOriginal()
        self.assertEqual(copied, SAMPLE_DIFF)
        self.assertEqual(len(emissions), 0)
        self.assertEqual(len(host.approvalRequests), 0)

        # Duplicate click submits strictly ONCE
        self.assertTrue(card.submitDecision("approved", "ok"))
        self.assertFalse(card.submitDecision("approved", "again"))
        self.assertFalse(card.submitDecision("rejected", "flip"))
        self.assertEqual(len(emissions), 1)

        # Forward to coordinator twice -> only ONE host request
        self.assertTrue(coord.submitApprovalDecision("A", "ap1", 1, "approved", "ok", card.draftDiff()))
        self.assertFalse(coord.submitApprovalDecision("A", "ap1", 1, "approved", "dup", card.draftDiff()))
        self.assertEqual(len(host.approvalRequests), 1)
        self.assertIn("# edited draft", host.approvalRequests[0].draftDiff)

        # New revision supersedes older pending approval
        coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 2, "kind": "approval_request", "payload": {
            "approvalId": "ap2", "revision": 1, "title": "补丁", "diffText": SAMPLE_DIFF,
        }})
        coord.ingestEvent({"conversationId": "A", "messageId": "m1", "attemptId": "r1", "sequence": 3, "kind": "approval_request", "payload": {
            "approvalId": "ap2", "revision": 2, "title": "补丁 v2", "diffText": SAMPLE_DIFF,
        }})
        self.assertFalse(coord.submitApprovalDecision("A", "ap2", 1, "approved", "stale"))
        self.assertTrue(coord.submitApprovalDecision("A", "ap2", 2, "rejected", "nope"))
        self.assertEqual(len(host.approvalRequests), 2)
        coord.close()

    def test_tool_card_attachment_preview_and_3d_citation_degradation(self):
        tc = ToolCallRecord(callId="tc-1", toolName="build_mesh", status="running", progress=0.5, progressText="50%", historical=True)
        tool_card = ExtendedToolCallCard(tc)
        tool_card.show()
        _flush()
        self.assertTrue(tool_card.historyBadge.isVisible())
        self.assertEqual(tool_card.progressBar.value(), 50)
        tool_card.close()

        scene = InMemorySceneCitationBridge(projectOpen=True)
        scene.registerLayer("s1", "ground", revision=3, cameraState={"distance": 10})
        host = RecordingHostAdapter(sceneBridge=scene)
        host.registerAttachmentBlob("att-1", _make_png_bytes(), "image/png")

        cite_ok = SceneCitationRef(1, "有效图层", citationId="c-ok", kind="scene", sceneId="s1", layerId="ground", revision=3)
        cite_exp = SceneCitationRef(2, "过期图层", citationId="c-exp", kind="scene", sceneId="s1", layerId="ground", revision=1)
        cite_del = SceneCitationRef(3, "已删图层", citationId="c-del", kind="layer", sceneId="s1", layerId="missing")

        res_ok = host.locateCitation(cite_ok)
        res_exp = host.locateCitation(cite_exp)
        res_del = host.locateCitation(cite_del)
        self.assertTrue(res_ok.ok)
        self.assertEqual(res_exp.status, "expired")
        self.assertEqual(res_del.status, "deleted")

        # Closing project degrades even previously valid citation to unavailable text
        scene.setProjectOpen(False)
        res_closed = host.locateCitation(cite_ok)
        self.assertFalse(res_closed.ok)
        self.assertEqual(res_closed.status, "unavailable")
        self.assertIn("s1", cite_ok.formatCopyText())

        clist = SceneCitationList()
        clist.setCitations([cite_ok, cite_exp, cite_del])
        clist.applyLocateResult(res_closed)
        self.assertEqual(len(clist.cards()), 3)
        self.assertIn("s1", clist.cards()[0].copyCitation())

    # ------------------------------------------------------------------
    # Batch D: Persistence reopen, M14 task bridge, Native vs Web, M8 rollback
    # ------------------------------------------------------------------
    def test_persistence_reopen_never_reexecutes_historical_tools(self):
        with tempfile.TemporaryDirectory(prefix="m16_test_") as tmp:
            path = Path(tmp) / "store.json"
            repo = ConversationRepository(JsonFilePersistenceAdapter(path))
            rec = repo.createConversation("持久会话", conversationId="P1")
            msg = repo.addMessage("P1", MessageRole.ASSISTANT, "半成品", messageId="mP", status="streaming")
            repo.upsertToolCall("P1", "mP", ToolCallRecord("tc-hist", "dangerous_op", status="running", messageId="mP"))
            rec.state = ConversationState.STREAMING
            rec.draft = "未发送草稿"
            rec.scrollAnchor = ScrollAnchor("mP", 14, False)
            self.assertTrue(repo.saveToPersistence())

            repo2 = ConversationRepository(JsonFilePersistenceAdapter(path))
            restored = repo2.loadFromPersistence(markHistoricalTools=True, resetActiveStreams=True)
            self.assertEqual(restored, 1)
            r2 = repo2.getConversation("P1")
            self.assertEqual(r2.state, ConversationState.IDLE)
            self.assertEqual(r2.draft, "未发送草稿")
            self.assertEqual(r2.scrollAnchor.offsetPx, 14)
            tc = repo2.findToolCall("P1", "tc-hist")
            self.assertTrue(tc.historical)
            self.assertEqual(tc.status, "cancelled")

    def test_native_and_web_adapters_produce_identical_text_and_m8_rollback(self):
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host)
        coord.createConversation("一致性", conversationId="C")

        vlist = VirtualMessageList()
        native = NativeConversationAdapter(coord, vlist)
        mock_web = _MockWebView()
        web = WebConversationAdapter(coord, webView=mock_web)
        native.attach()
        web.attach()

        rep = MockEventReplayer(coord, buildSampleEvents())
        # Re-map sample events to conversation C
        events = [dict(e, conversationId="C") for e in buildSampleEvents()]
        MockEventReplayer(coord, events).replayAll()
        vlist.flushUpdates()
        _flush()

        final_repo_text = coord.repository.getMessage("C", "m-a-1").content
        self.assertEqual(native.renderedRawText("m-a-1"), final_repo_text)
        self.assertEqual(web.renderedRawText("m-a-1"), final_repo_text)
        self.assertEqual(mock_web.messages["m-a-1"], final_repo_text)

        # Rollback export into legacy M8 AssistantPanel preserves full raw content
        panel = AssistantPanel()
        SingleSessionFallbackAdapter.exportToAssistantPanel(coord.repository.getConversation("C"), panel)
        self.assertEqual(panel.message("m-a-1").content, final_repo_text)
        native.detach()
        web.detach()
        vlist.close()
        panel.close()
        coord.close()

    # ------------------------------------------------------------------
    # Workspace: wide/narrow drawers, Esc priority, IME safety, accessibility
    # ------------------------------------------------------------------
    def test_workspace_responsive_esc_priority_ime_and_a11y(self):
        task_bridge = InMemoryTaskCenterBridge()
        host = RecordingHostAdapter(taskBridge=task_bridge)
        coord = ConversationCoordinator(host=host)
        coord.createConversation("主会话", conversationId="W1")

        ws = ConversationWorkspace(coord, shortcutMode=SendShortcutMode.ENTER)
        ws.resize(1120, 720)
        ws.show()
        _flush()
        self.assertFalse(ws.isNarrowMode())
        self.assertTrue(ws.accessibleName())
        self.assertTrue(ws.convListWidget.accessibleName())
        self.assertTrue(ws.messageList.accessibleName())

        # IME composition blocks Enter submission in reused M8 ChatInput
        ws.chatInput.setText("你好")
        ime = QInputMethodEvent("nihao", [])
        QCoreApplication.sendEvent(ws.chatInput.editor, ime)
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return)
        self.assertEqual(len(host.sendRequests), 0)
        ime_end = QInputMethodEvent("", [])
        QCoreApplication.sendEvent(ws.chatInput.editor, ime_end)
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return)
        self.assertEqual(len(host.sendRequests), 1)
        self.assertEqual(coord.repository.getConversation("W1").state, ConversationState.STREAMING)
        self.assertTrue(task_bridge.tasks)

        # Narrow mode + Esc priority: drawer closes first, THEN stop request fires!
        ws.resize(620, 700)
        _flush()
        self.assertTrue(ws.isNarrowMode())
        ws.toggleSidebar()
        ws.toggleDetails()
        self.assertEqual(ws.openDrawers(), ["sidebar", "details"])

        QTest.keyClick(ws, Qt.Key_Escape)
        self.assertEqual(ws.openDrawers(), ["sidebar"])
        self.assertEqual(len(host.stopRequests), 0)

        QTest.keyClick(ws, Qt.Key_Escape)
        self.assertEqual(ws.openDrawers(), [])
        self.assertEqual(len(host.stopRequests), 0)

        QTest.keyClick(ws, Qt.Key_Escape)
        self.assertEqual(len(host.stopRequests), 1)
        self.assertEqual(coord.repository.getConversation("W1").state, ConversationState.STOPPING)

        # Theme & density switching stability
        setTheme(Theme.DARK)
        setDensity(DensityMode.COMPACT)
        _flush()
        ws.close()

    # ------------------------------------------------------------------
    # Additional P1-10 coverage: bridges, cleanup, IME/Esc/A11y, fallback
    # ------------------------------------------------------------------
    def test_m14_task_bridge_m15_citation_bridge_and_no_hard_deps(self):
        # Verify conversations subpackage loads without numpy/vispy/WebEngine/M14/M15 hard deps
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO_ROOT
        env["QT_QPA_PLATFORM"] = "offscreen"
        code = "\n".join([
            "import sys",
            "for blocked in ('numpy', 'vispy', 'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngineCore'):",
            "    sys.modules[blocked] = None",
            "import qfluentwidgets.components.conversations as m",
            "assert hasattr(m, 'ConversationCoordinator')",
            "loaded = [k for k in sys.modules if 'point_cloud' in k or 'viewport3d' in k or 'task_center' in k]",
            "assert not loaded, f'unexpected hard deps: {loaded}'",
            "print('OK')",
        ])
        proc = subprocess.run([sys.executable, "-B", "-c", code], env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("OK", proc.stdout)

        # M14 TaskCenterBridge lifecycle sync & cancel on delete
        task_bridge = InMemoryTaskCenterBridge()
        scene_bridge = InMemorySceneCitationBridge(projectOpen=True)
        scene_bridge.registerLayer("s1", "ground", revision=2, cameraState={"distance": 8})
        host = RecordingHostAdapter(taskBridge=task_bridge, sceneBridge=scene_bridge)
        coord = ConversationCoordinator(host=host)
        coord.createConversation("M14任务", conversationId="M14")
        coord.sendMessage("M14", "执行网格任务", assistantMessageId="m1", attemptId="a1")
        self.assertEqual(task_bridge.tasks["M14:a1"]["status"], "running")

        coord.ingestEvent({
            "conversationId": "M14", "messageId": "m1", "attemptId": "a1", "sequence": 1,
            "kind": "tool_call",
            "payload": {"callId": "tc1", "toolName": "voxelize", "status": "running", "progress": 0.3},
        })
        self.assertEqual(task_bridge.tasks["M14:tool:tc1"]["status"], "running")
        self.assertEqual(task_bridge.tasks["M14:tool:tc1"]["progress"], 0.3)

        coord.ingestEvent({
            "conversationId": "M14", "messageId": "m1", "attemptId": "a1", "sequence": 2,
            "kind": "tool_progress",
            "payload": {"callId": "tc1", "status": "succeeded", "progress": 1.0, "progressText": "完成"},
        })
        self.assertEqual(task_bridge.tasks["M14:tool:tc1"]["status"], "succeeded")

        coord.ingestEvent({
            "conversationId": "M14", "messageId": "m1", "attemptId": "a1", "sequence": 3,
            "kind": "error", "payload": {"error": "模拟失败"},
        })
        self.assertEqual(task_bridge.tasks["M14:a1"]["status"], "failed")

        # Delete during active stream cancels M14 task
        coord.createConversation("待删任务", conversationId="DEL")
        coord.sendMessage("DEL", "运行中删除", assistantMessageId="md", attemptId="ad")
        self.assertEqual(task_bridge.tasks["DEL:ad"]["status"], "running")
        self.assertTrue(coord.deleteConversation("DEL"))
        self.assertEqual(task_bridge.tasks["DEL:ad"]["status"], "cancelled")

        # M15 removeLayer degrades cleanly and default host without M15 bridge degrades to unavailable
        cite = SceneCitationRef(1, "地面层", citationId="c1", kind="scene", sceneId="s1", layerId="ground", revision=2)
        self.assertTrue(host.locateCitation(cite).ok)
        scene_bridge.removeLayer("s1", "ground")
        removed_res = host.locateCitation(cite)
        self.assertFalse(removed_res.ok)
        self.assertEqual(removed_res.status, "deleted")

        bare_host = RecordingHostAdapter()  # no M15 bridge injected
        bare_res = bare_host.locateCitation(cite)
        self.assertFalse(bare_res.ok)
        self.assertEqual(bare_res.status, "unavailable")
        self.assertIn("ground", cite.formatCopyText())
        coord.close()

    def test_cross_conversation_state_cleanup_and_tombstone_reopen(self):
        with tempfile.TemporaryDirectory(prefix="m16_xconv_") as tmp:
            path = Path(tmp) / "store.json"
            repo = ConversationRepository(JsonFilePersistenceAdapter(path))
            coord = ConversationCoordinator(repository=repo, host=RecordingHostAdapter())
            ws = ConversationWorkspace(coord)
            ws.resize(1000, 680)
            ws.show()
            _flush()

            ws.createConversation("会话A", conversationId="A")
            populateLongConversation(repo.getConversation("A"), 30)
            ws.adapter.renderConversation(repo.getConversation("A"))
            ws.chatInput.setText("草稿A")
            att_a = AttachmentRef("att-a", "a.png", "image/png", 128, kind="image", previewText="A附件")
            ws.addDraftAttachment(att_a)
            ws.messageList.scrollToIndex(12, 6)
            ws.messageList.setSelectedMessageId("msg-00012")
            _flush()

            ws.createConversation("会话B", conversationId="B")
            ws.chatInput.setText("草稿B")
            _flush()
            self.assertEqual(repo.getDraft("A"), "草稿A")
            self.assertEqual(len(repo.getDraftAttachments("A")), 1)
            self.assertEqual(repo.getDraft("B"), "草稿B")

            # Switch back to A -> draft, attachment, selection, and scroll anchor restored
            ws.switchConversation("A")
            _flush()
            self.assertEqual(ws.chatInput.text(), "草稿A")
            self.assertEqual(len(ws.draftAttachmentStrip.chips()), 1)
            self.assertEqual(ws.messageList.selectedMessageId(), "msg-00012")
            self.assertFalse(ws.messageList.isFollowingBottom())

            # Unbinding a pooled row clears accessible metadata and raw text
            row = next(iter(ws.messageList._activeRows.values()))
            self.assertTrue(row.accessibleName())
            row.unbind()
            self.assertEqual(row.accessibleName(), "")
            self.assertEqual(row.accessibleDescription(), "")
            self.assertEqual(row.rawText(), "")

            # Delete B, persist snapshot, reopen -> tombstone prevents resurrection
            coord.deleteConversation("B")
            self.assertTrue(repo.saveToPersistence())
            ws.close()

            repo2 = ConversationRepository(JsonFilePersistenceAdapter(path))
            repo2.loadFromPersistence()
            coord2 = ConversationCoordinator(repository=repo2, host=RecordingHostAdapter())
            self.assertIsNotNone(repo2.getConversation("A"))
            self.assertIsNone(repo2.getConversation("B"))
            res = coord2.ingestEvent({
                "conversationId": "B", "messageId": "mb", "attemptId": "rb",
                "sequence": 1, "kind": "delta", "payload": {"text": "幽灵消息"},
            })
            self.assertEqual(res.status, IngestStatus.DELETED_CONVERSATION)
            coord2.close()

    def test_approval_supersede_event_virtual_fallback_and_attachment_token(self):
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host)
        coord.createConversation("审批与回退", conversationId="F")
        coord.ingestEvent({
            "conversationId": "F", "messageId": "mf", "attemptId": "rf", "sequence": 1,
            "kind": "approval_request",
            "payload": {"approvalId": "ap-sup", "revision": 1, "title": "旧版审批", "diffText": SAMPLE_DIFF},
        })
        coord.ingestEvent({
            "conversationId": "F", "messageId": "mf", "attemptId": "rf", "sequence": 2,
            "kind": "approval_supersede",
            "payload": {"approvalId": "ap-sup", "newRevision": 3},
        })
        ap = coord.repository.findApproval("F", "ap-sup", 1)
        self.assertTrue(ap.superseded)
        self.assertEqual(ap.supersededByRevision, 3)
        self.assertFalse(coord.submitApprovalDecision("F", "ap-sup", 1, "approved", "stale"))
        self.assertEqual(len(host.approvalRequests), 0)

        # VirtualMessageList fallback (virtualization disabled -> all rows materialized)
        vlist = VirtualMessageList(virtualizationEnabled=True)
        vlist.resize(640, 320)
        vlist.show()
        rec = ConversationRecord("vfb")
        populateLongConversation(rec, 25)
        vlist.setMessages(rec.messages)
        _flush()
        vis_virt = vlist.activeRowCount()
        vlist.setVirtualizationEnabled(False)
        _flush()
        self.assertEqual(vlist.activeRowCount(), 25)
        self.assertGreater(vlist.activeRowCount(), vis_virt)
        vlist.setVirtualizationEnabled(True)
        _flush()
        self.assertLess(vlist.activeRowCount(), 25)
        vlist.close()

        # AttachmentChip stale resolve token rejection
        from qfluentwidgets.components.conversations import AttachmentChip, AttachmentResolveResult
        chip = AttachmentChip(AttachmentRef("att-tok", "preview.png", "image/png", 512, kind="image"))
        tok1 = chip.nextResolveToken()
        tok2 = chip.nextResolveToken()
        res = AttachmentResolveResult(True, "att-tok", previewBytes=_make_png_bytes(), mimeType="image/png")
        self.assertFalse(chip.applyResolvedPreview(res, tok1))
        self.assertTrue(chip.applyResolvedPreview(res, tok2))
        chip.close()
        coord.close()

    def test_ime_lifecycle_esc_search_priority_and_a11y_interfaces(self):
        host = RecordingHostAdapter()
        coord = ConversationCoordinator(host=host)
        coord.createConversation("无障碍会话", conversationId="A11Y")
        ws = ConversationWorkspace(coord, shortcutMode=SendShortcutMode.ENTER)
        ws.resize(1100, 700)
        ws.show()
        _flush()

        # Multi-step Chinese IME composition + commitString + focusOut reset
        ws.chatInput.editor.setFocus()
        _flush()
        QCoreApplication.sendEvent(ws.chatInput.editor, QInputMethodEvent("z", []))
        self.assertTrue(ws.chatInput.isComposing())
        QCoreApplication.sendEvent(ws.chatInput.editor, QInputMethodEvent("zhongwen", []))
        self.assertTrue(ws.chatInput.isComposing())
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return)
        self.assertEqual(len(host.sendRequests), 0)

        commit_ev = QInputMethodEvent("", [])
        commit_ev.setCommitString("中文")
        QCoreApplication.sendEvent(ws.chatInput.editor, commit_ev)
        self.assertFalse(ws.chatInput.isComposing())
        # Synthetic Key_Return under offscreen (no OS IME intercepting Return) still reaches
        # QPlainTextEdit and inserts a newline; sendRequested remains strictly blocked.
        self.assertEqual(ws.chatInput.text().lstrip("\n"), "中文")

        # focusOut while composing clears composing state so later submits are not stuck
        QCoreApplication.sendEvent(ws.chatInput.editor, QInputMethodEvent("pi", []))
        self.assertTrue(ws.chatInput.isComposing())
        ws.searchEdit.setFocus()
        _flush()
        self.assertFalse(ws.chatInput.isComposing())

        # Shift+Enter inserts newline without sending in ENTER mode
        ws.chatInput.editor.setFocus()
        _flush()
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return, Qt.ShiftModifier)
        self.assertEqual(len(host.sendRequests), 0)
        self.assertIn("\n", ws.chatInput.text())

        # CTRL_ENTER mode requires Ctrl modifier
        ws.chatInput.setShortcutMode(SendShortcutMode.CTRL_ENTER)
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return)
        self.assertEqual(len(host.sendRequests), 0)
        QTest.keyClick(ws.chatInput.editor, Qt.Key_Return, Qt.ControlModifier)
        self.assertEqual(len(host.sendRequests), 1)

        # Esc priority step 2: active search filter clears & unfocuses BEFORE stop fires
        ws.searchEdit.setText("筛选")
        ws.searchEdit.setFocus()
        _flush()
        QTest.keyClick(ws, Qt.Key_Escape)
        self.assertEqual(ws.searchEdit.text(), "")
        self.assertEqual(len(host.stopRequests), 0)
        self.assertEqual(coord.repository.getConversation("A11Y").state, ConversationState.STREAMING)

        # Esc priority step 3: now stops the active stream
        QTest.keyClick(ws, Qt.Key_Escape)
        self.assertEqual(len(host.stopRequests), 1)
        self.assertEqual(coord.repository.getConversation("A11Y").state, ConversationState.STOPPING)

        # QAccessible interface & non-empty names on key interactive controls
        for widget in (
            ws,
            ws.convListWidget,
            ws.searchEdit,
            ws.messageList,
            ws.chatInput.editor,
            ws.chatInput.sendButton,
            ws.chatInput.stopButton,
            ws.newConvBtn,
            ws.detailsToggleBtn,
        ):
            iface = QAccessible.queryAccessibleInterface(widget)
            self.assertIsNotNone(iface, f"Missing QAccessibleInterface for {widget.objectName()}")
            self.assertTrue(bool(widget.accessibleName()), f"Missing accessibleName for {widget.objectName()}")

        # Card accessible interfaces
        ap_card = EditableApprovalCard(ApprovalRecord("ap-a11y", 1, title="审批无障碍"))
        tc_card = ExtendedToolCallCard(ToolCallRecord("tc-a11y", "tool_a11y", status="running", progress=0.5))
        sc_list = SceneCitationList()
        sc_list.setCitations([SceneCitationRef(1, "引用无障碍", kind="scene", sceneId="s1", layerId="l1")])
        sc_card = sc_list.cards()[0]
        for card in (ap_card, tc_card, sc_card):
            self.assertIsNotNone(QAccessible.queryAccessibleInterface(card))
            self.assertTrue(bool(card.accessibleName()))
            card.close()
        sc_list.close()
        ws.close()


    def test_workspace_dark_theme_styles_list_and_details(self):
        from qfluentwidgets import (
            SemanticColor,
            colorToQss,
            isDarkThemeMode,
            semanticColor,
            setTheme,
            Theme,
        )

        app = QApplication.instance() or QApplication([])
        prev_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
        try:
            setTheme(Theme.DARK)
            host = RecordingHostAdapter()
            coord = ConversationCoordinator(host=host)
            coord.createConversation("深色会话", conversationId="D1")
            ws = ConversationWorkspace(coord)
            try:
                ws.resize(1000, 680)
                ws.show()
                _flush()
                style = ws.styleSheet()
                for selector in (
                    "QListWidget#cwConvList",
                    "QListWidget#cwConvList::item:selected",
                    "QTabWidget#cwDetailsTabs::pane",
                    "QTabWidget#cwDetailsTabs QTabBar::tab:selected",
                    "QTabWidget#cwDetailsTabs QScrollArea",
                ):
                    self.assertIn(selector, style)
                expected_bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=ws))
                self.assertIn(f"background-color: {expected_bg}", style)
                # Rendered conversation list must not remain default white
                img = ws.grab().toImage()
                center = ws.convListWidget.mapTo(ws, ws.convListWidget.rect().center())
                px = img.pixelColor(center.x(), center.y())
                if px.isValid():
                    self.assertLess(px.lightness(), 128, f"convList still light: {px.name()}")
            finally:
                ws.close()
                app.processEvents()
        finally:
            setTheme(prev_theme)


if __name__ == "__main__":
    unittest.main()
