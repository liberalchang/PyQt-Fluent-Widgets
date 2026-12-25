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
from PySide6.QtGui import QColor, QImage, QInputMethodEvent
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


if __name__ == "__main__":
    unittest.main()
