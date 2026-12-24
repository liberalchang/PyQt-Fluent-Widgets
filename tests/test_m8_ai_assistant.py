# coding:utf-8
"""
M8 AI assistant components regression tests (offscreen, stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m8_ai_assistant.py -v
"""

import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import qfluentwidgets as q
from qfluentwidgets import (
    ApprovalCard,
    ApprovalStatus,
    AssistantMessage,
    AssistantMessageRole,
    AssistantPanel,
    AssistantState,
    ChatConversationView,
    ChatInput,
    ChatMessageWidget,
    ChatRole,
    CitationItem,
    CitationView,
    CodeBlock,
    CodeBlockWidget,
    DensityMode,
    DiffFile,
    DiffHunk,
    DiffLine,
    DiffLineType,
    DiffView,
    DiffViewMode,
    FluentIcon,
    SendShortcutMode,
    SuggestionCard,
    SuggestionCardGroup,
    SuggestionItem,
    SuggestionLayout,
    Theme,
    ToolCallCard,
    ToolCallStatus,
    parseUnifiedDiff,
    resetDesignTokens,
    setDensity,
    setTheme,
)


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


SAMPLE_DIFF = """diff --git a/src/calc.py b/src/calc.py
--- a/src/calc.py
+++ b/src/calc.py
@@ -1,4 +1,5 @@ def add
 def add(a, b):
-    return a + b
+    # preserve float precision
+    return float(a) + float(b)
\\ No newline at end of file
"""

MULTI_FILE_DIFF = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1 +1 @@
-old_a
+new_a
diff --git a/b.bin b/b.bin
Binary files a/b.bin and b/b.bin differ
"""


class TestM8AIAssistant(unittest.TestCase):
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
    # 1. Exports, no-NumPy/no-Vispy import safety, existing chat compat
    # ------------------------------------------------------------------
    def test_exports_and_import_without_numpy_or_vispy(self):
        expected = (
            "AssistantPanel",
            "AssistantState",
            "AssistantMessageRole",
            "AssistantMessage",
            "ChatInput",
            "SendShortcutMode",
            "SuggestionCard",
            "SuggestionCardGroup",
            "SuggestionItem",
            "SuggestionLayout",
            "ToolCallCard",
            "ToolCallStatus",
            "CodeBlock",
            "CodeBlockWidget",
            "DiffView",
            "DiffViewMode",
            "DiffLineType",
            "DiffLine",
            "DiffHunk",
            "DiffFile",
            "parseUnifiedDiff",
            "ApprovalCard",
            "ApprovalStatus",
            "CitationView",
            "CitationItem",
        )
        for name in expected:
            self.assertTrue(hasattr(q, name), f"Missing top-level export: {name}")
        self.assertIs(CodeBlock, CodeBlockWidget)

        script = (
            "import sys; sys.modules['numpy'] = None; sys.modules['vispy'] = None; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "from qfluentwidgets import AssistantPanel, ChatInput, SuggestionCard, "
            "ToolCallCard, CodeBlock, DiffView, ApprovalCard, CitationView; "
            "print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("OK", proc.stdout)

    def test_legacy_chat_widgets_compatible(self):
        conv = ChatConversationView()
        msg = conv.addMessage(ChatRole.USER, ["你好", ("python", "print(1)")])
        self.assertIsInstance(msg, ChatMessageWidget)
        self.assertEqual(len(conv.messages()), 1)
        self.assertIn("print(1)", msg.plainText())
        conv.clear()
        self.assertEqual(len(conv.messages()), 0)

        from qfluentwidgets.components.chat_web import StreamingChatView
        self.assertTrue(callable(StreamingChatView))
        conv.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 2. CodeBlock / CodeBlockWidget compatibility & copy feedback
    # ------------------------------------------------------------------
    def test_code_block_compat_copy_feedback_and_height_cap(self):
        cb = CodeBlock("python", "x = 1\ny = 2")
        self.assertIsInstance(cb, CodeBlockWidget)
        self.assertEqual(cb.language(), "python")
        self.assertEqual(cb.code(), "x = 1\ny = 2")

        copied = []
        cb.copied.connect(copied.append)
        cb.setCopyFeedbackDuration(50)
        cb.copyCode()
        self.assertEqual(copied, ["x = 1\ny = 2"])
        self.assertEqual(QApplication.clipboard().text(), "x = 1\ny = 2")
        self.assertTrue(cb.isCopyFeedbackActive())
        self.assertTrue(cb.copyStatusLabel.isVisibleTo(cb) or not cb.copyStatusLabel.isHidden())

        _flush(120)
        self.assertFalse(cb.isCopyFeedbackActive())

        # Long code height cap
        cb.setMaxLines(6)
        long_code = "\n".join(f"line_{i} = {i}" for i in range(40))
        cb.setCode(long_code)
        max_expected = 6 * cb.codeEdit.fontMetrics().lineSpacing() + 30
        self.assertLessEqual(cb.codeEdit.height(), max_expected)

        # Theme & density switching
        setTheme(Theme.DARK)
        setDensity(DensityMode.COMPACT)
        _flush()
        setDensity(DensityMode.COMFORTABLE)
        _flush()
        cb.setLanguage("json")
        self.assertEqual(cb.language(), "json")
        cb.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 3. ChatInput: shortcuts, IME safety, max length, busy/stopping
    # ------------------------------------------------------------------
    def test_chat_input_shortcuts_ime_and_limits(self):
        inp = ChatInput(maxLength=10, shortcutMode=SendShortcutMode.ENTER)
        inp.show()
        _flush()

        sent = []
        stops = []
        exceeded = []
        inp.sendRequested.connect(sent.append)
        inp.stopRequested.connect(lambda: stops.append(True))
        inp.limitExceeded.connect(lambda cur, mx: exceeded.append((cur, mx)))

        inp.setText("hello")
        self.assertEqual(inp.countLabel.text(), "5 / 10")
        self.assertTrue(inp.canSend())

        # IME composing blocks Enter submit
        ime_start = QInputMethodEvent("ni", [])
        QApplication.sendEvent(inp.editor, ime_start)
        self.assertTrue(inp.isComposing())
        QTest.keyClick(inp.editor, Qt.Key_Return)
        self.assertEqual(sent, [])

        # End composition, Enter submits
        ime_end = QInputMethodEvent("", [])
        QApplication.sendEvent(inp.editor, ime_end)
        self.assertFalse(inp.isComposing())
        QTest.keyClick(inp.editor, Qt.Key_Return)
        self.assertEqual(sent, ["hello"])

        # Switch to CTRL_ENTER mode
        inp.setShortcutMode(SendShortcutMode.CTRL_ENTER)
        inp.setText("abc")
        QTest.keyClick(inp.editor, Qt.Key_Return)
        self.assertEqual(sent, ["hello"])  # Enter inserts newline, does not send
        self.assertIn("\n", inp.text())
        QTest.keyClick(inp.editor, Qt.Key_Return, Qt.ControlModifier)
        self.assertEqual(len(sent), 2)

        # Max length overflow blocks send and emits limitExceeded
        inp.setText("1234567890123")
        self.assertTrue(inp.isOverLimit())
        self.assertFalse(inp.canSend())
        self.assertTrue(exceeded)
        self.assertEqual(inp.countLabel.text(), "13 / 10")

        # Busy & stopping states
        inp.setText("ok")
        inp.setBusy(True)
        self.assertFalse(inp.canSend())
        self.assertTrue(inp.stopButton.isVisible())
        inp.stopButton.click()
        self.assertEqual(stops, [True])

        inp.setStopping(True)
        self.assertFalse(inp.stopButton.isEnabled())
        self.assertTrue(inp.editor.isReadOnly())

        inp.setBusy(False)
        self.assertFalse(inp.isStopping())
        self.assertTrue(inp.canSend())

        # Clear & focus
        inp.clear()
        self.assertEqual(inp.text(), "")
        self.assertFalse(inp.canSend())
        self.assertTrue(bool(inp.editor.accessibleName()))

        inp.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 4. SuggestionCard & SuggestionCardGroup
    # ------------------------------------------------------------------
    def test_suggestion_card_click_keyboard_disabled_and_group_layout(self):
        item1 = SuggestionItem(title="总结", description="摘要内容", prompt="请总结", icon=FluentIcon.CHAT, tags=("快",))
        item2 = SuggestionItem(title="禁用项", description="不可用", enabled=False)

        group = SuggestionCardGroup([item1, item2], layoutMode=SuggestionLayout.GRID, columns=2)
        group.show()
        _flush()

        picked = []
        group.suggestionSelected.connect(picked.append)

        cards = group.cards()
        self.assertEqual(len(cards), 2)
        self.assertTrue(bool(cards[0].accessibleName()))

        # Click enabled card
        cards[0].trigger()
        self.assertEqual(len(picked), 1)
        self.assertEqual(picked[0].effective_prompt, "请总结")

        # Keyboard activate
        cards[0].setFocus()
        QTest.keyClick(cards[0], Qt.Key_Return)
        self.assertEqual(len(picked), 2)

        # Disabled card ignores click & keyboard
        self.assertFalse(cards[1].isEnabled())
        cards[1].trigger()
        QTest.keyClick(cards[1], Qt.Key_Space)
        self.assertEqual(len(picked), 2)

        # Layout mode switch
        group.setLayoutMode(SuggestionLayout.LIST)
        self.assertEqual(group.layoutMode(), SuggestionLayout.LIST)
        row0, col0, _, _ = group.gridLayout.getItemPosition(0)
        row1, col1, _, _ = group.gridLayout.getItemPosition(1)
        self.assertEqual((row0, col0), (0, 0))
        self.assertEqual((row1, col1), (1, 0))

        group.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 5. ToolCallCard: states, live output, collapse/expand, copy
    # ------------------------------------------------------------------
    def test_tool_call_card_states_expand_and_copy(self):
        card = ToolCallCard("search_docs", arguments={"query": "fluent"}, status=ToolCallStatus.PENDING)
        card.show()
        _flush()

        self.assertFalse(card.isExpanded())
        expanded_events = []
        card.expandedChanged.connect(expanded_events.append)
        card.toggleExpanded()
        self.assertTrue(card.isExpanded())
        self.assertEqual(expanded_events, [True])

        card.updateState(status=ToolCallStatus.RUNNING, durationMs=250)
        self.assertEqual(card.status(), ToolCallStatus.RUNNING)
        self.assertEqual(card.durationLabel.text(), "250 ms")

        card.appendOutput("line 1\n")
        card.appendOutput("line 2")
        self.assertIn("line 2", card.result())

        card.updateState(status=ToolCallStatus.FAILED, error="timeout", durationMs=1500)
        self.assertEqual(card.durationLabel.text(), "1.50 s")
        self.assertIn("timeout", card.errorLabel.text())

        copied = []
        card.copied.connect(copied.append)
        card.copyAll()
        self.assertEqual(len(copied), 1)
        self.assertIn("search_docs", copied[0])
        self.assertIn("timeout", copied[0])
        self.assertTrue(bool(card.accessibleName()))

        card.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 6. DiffView: parse, stats, split toggle, hunk fold, theme, copy
    # ------------------------------------------------------------------
    def test_diff_view_parse_stats_modes_and_folding(self):
        files = parseUnifiedDiff(SAMPLE_DIFF)
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].display_path, "src/calc.py")
        self.assertEqual(files[0].added_count, 2)
        self.assertEqual(files[0].deleted_count, 1)

        multi = parseUnifiedDiff(MULTI_FILE_DIFF)
        self.assertEqual(len(multi), 2)
        self.assertTrue(multi[1].is_binary)
        self.assertEqual(multi[0].added_count, 1)
        self.assertEqual(multi[0].deleted_count, 1)

        dv = DiffView(SAMPLE_DIFF)
        dv.show()
        _flush()

        self.assertEqual(dv.stats(), (2, 1))
        self.assertEqual(dv.hunkCount(), 1)
        self.assertTrue(dv.isHunkExpanded(0))
        dv.setHunkExpanded(0, False)
        self.assertFalse(dv.isHunkExpanded(0))
        dv.setHunkExpanded(0, True)

        modes = []
        dv.viewModeChanged.connect(modes.append)
        dv.toggleViewMode()
        self.assertEqual(dv.viewMode(), DiffViewMode.SPLIT)
        self.assertEqual(modes, [DiffViewMode.SPLIT])

        copied = []
        dv.copied.connect(copied.append)
        dv.copyDiff()
        self.assertEqual(copied, [SAMPLE_DIFF])
        self.assertTrue(dv.isCopyFeedbackActive())

        # Structured files input
        struct_file = DiffFile(
            old_path="a/x.txt",
            new_path="b/x.txt",
            hunks=[
                DiffHunk(
                    1,
                    1,
                    1,
                    2,
                    lines=[
                        DiffLine(DiffLineType.DELETE, "old", old_line=1),
                        DiffLine(DiffLineType.ADD, "new1", new_line=1),
                        DiffLine(DiffLineType.ADD, "new2", new_line=2),
                    ],
                )
            ],
        )
        dv.setFiles([struct_file])
        self.assertEqual(dv.stats(), (2, 1))

        setTheme(Theme.DARK)
        _flush()
        setTheme(Theme.LIGHT)
        _flush()
        dv.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 7. ApprovalCard: decide & lock, reject, timeout expire, cancel
    # ------------------------------------------------------------------
    def test_approval_card_decision_locking_and_timeout(self):
        c1 = ApprovalCard("写入配置", "将修改 config.json", riskLevel="high", diff=SAMPLE_DIFF)
        decisions = []
        c1.decided.connect(lambda st, r: decisions.append((st, r)))

        self.assertEqual(c1.status(), ApprovalStatus.PENDING)
        self.assertFalse(c1.isLocked())
        self.assertTrue(c1.approve("同意"))
        self.assertEqual(c1.status(), ApprovalStatus.APPROVED)
        self.assertTrue(c1.isLocked())
        self.assertFalse(c1.approveButton.isEnabled())
        self.assertFalse(c1.rejectButton.isEnabled())

        # Subsequent decisions must be ignored
        self.assertFalse(c1.reject("反悔"))
        self.assertFalse(c1.expire())
        self.assertFalse(c1.cancel())
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0], (ApprovalStatus.APPROVED, "同意"))

        # Reject path
        c2 = ApprovalCard("删除文件", riskLevel="medium")
        self.assertTrue(c2.reject("风险过高"))
        self.assertEqual(c2.status(), ApprovalStatus.REJECTED)
        self.assertTrue(c2.isLocked())

        # Cancel path
        c3 = ApprovalCard("取消测试")
        self.assertTrue(c3.cancel("用户退出"))
        self.assertEqual(c3.status(), ApprovalStatus.CANCELLED)
        self.assertTrue(c3.isLocked())

        # Timeout expire path
        c4 = ApprovalCard("超时测试", timeoutMs=40)
        expired = []
        c4.expired.connect(lambda: expired.append(True))
        _flush(120)
        self.assertEqual(c4.status(), ApprovalStatus.EXPIRED)
        self.assertTrue(c4.isLocked())
        self.assertEqual(expired, [True])

        for c in (c1, c2, c3, c4):
            c.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 8. CitationView: click, keyboard, highlight
    # ------------------------------------------------------------------
    def test_citation_view_signals_and_highlight(self):
        c1 = CitationItem(index=1, title="文档 A", source="docs/a.md", snippet="摘要 A")
        c2 = CitationItem(index=2, title="文档 B", source="docs/b.md", snippet="摘要 B")
        cv = CitationView([c1, c2])
        cv.show()
        _flush()

        clicked = []
        activated = []
        cv.citationClicked.connect(clicked.append)
        cv.citationActivated.connect(activated.append)

        self.assertIs(cv.citationByIndex(2), c2)
        cv.highlightCitation(2)
        self.assertEqual(cv.highlightedIndex(), 2)

        row0 = cv._itemWidgets[0]
        self.assertTrue(bool(row0.accessibleName()))
        self.assertTrue(bool(row0.toolTip()))
        row0.setFocus()
        QTest.keyClick(row0, Qt.Key_Return)
        self.assertEqual(activated, [1])
        self.assertIs(clicked[0], c1)
        self.assertEqual(cv.highlightedIndex(), 1)

        cv.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 9. AssistantPanel: state machine, stop/retry, scroll follow, keyboard
    # ------------------------------------------------------------------
    def test_assistant_panel_state_machine_stop_fail_retry(self):
        panel = AssistantPanel(
            suggestions=[SuggestionItem("你好", prompt="你好助手")],
        )
        panel.show()
        panel.resize(600, 500)
        _flush()

        self.assertEqual(panel.state(), AssistantState.IDLE)
        self.assertEqual(panel.contentStack.currentIndex(), 0)  # empty state

        sends, stops, retries, states = [], [], [], []
        panel.setSendHandler(sends.append)
        panel.setStopHandler(stops.append)
        panel.setRetryHandler(lambda mid, p: retries.append((mid, p)))
        panel.stateChanged.connect(states.append)

        # Roles
        panel.addMessage(AssistantMessageRole.SYSTEM, "系统提示")
        panel.addMessage(AssistantMessageRole.TOOL, "工具摘要")
        panel.sendMessage("请帮我分析")
        self.assertEqual(sends, ["请帮我分析"])
        self.assertEqual(panel.contentStack.currentIndex(), 1)

        # Stream + stop keeping partial content
        mid1 = panel.beginStream()
        self.assertEqual(panel.state(), AssistantState.STREAMING)
        self.assertTrue(panel.appendStream("第一段 ", mid1))
        self.assertTrue(panel.appendStream("第二段", mid1))

        # Cannot send while streaming
        self.assertIsNone(panel.sendMessage("忽略"))

        # Request stop via Escape key
        QTest.keyClick(panel, Qt.Key_Escape)
        self.assertEqual(panel.state(), AssistantState.STOPPING)
        self.assertEqual(stops, [mid1])
        self.assertFalse(panel.requestStop())  # double stop rejected
        self.assertFalse(panel.appendStream("不应追加", mid1))

        self.assertTrue(panel.finishStop(mid1))
        self.assertEqual(panel.state(), AssistantState.IDLE)
        self.assertEqual(panel.message(mid1).content, "第一段 第二段")
        self.assertEqual(panel.message(mid1).status, "stopped")

        # Stream + fail + retry
        mid2 = panel.beginStream()
        panel.appendStream("部分内容 [1]", mid2)
        panel.setCitations([CitationItem(index=1, title="来源1", source="s1")], mid2)
        self.assertTrue(panel.failStream("网络超时", mid2))
        self.assertEqual(panel.state(), AssistantState.ERROR)
        self.assertEqual(panel.message(mid2).error, "网络超时")

        # Trigger retry via button
        panel._messageRows[mid2].retryButton.click()
        self.assertEqual(retries, [(mid2, "请帮我分析")])

        # Inline citation link activation
        cite_hits = []
        panel.citationClicked.connect(cite_hits.append)
        panel._messageRows[mid2]._onLinkActivated("cite:1")
        self.assertEqual(len(cite_hits), 1)
        self.assertEqual(cite_hits[0].index, 1)

        # Clear resets everything
        panel.clear()
        self.assertEqual(len(panel.messages()), 0)
        self.assertEqual(panel.state(), AssistantState.IDLE)
        self.assertEqual(panel.contentStack.currentIndex(), 0)

        panel.deleteLater()
        _flush()

    def test_assistant_panel_scroll_follow_behavior(self):
        panel = AssistantPanel()
        panel.resize(480, 300)
        panel.show()
        _flush()

        for i in range(20):
            panel.addMessage(AssistantMessageRole.ASSISTANT, f"第 {i} 条较长的测试消息\n内容行 A\n内容行 B")
        _flush(30)

        bar = panel.scrollArea.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        self.assertTrue(panel.isFollowingBottom())

        # User scrolls up -> stops auto-follow and shows jump button
        bar.setValue(0)
        _flush()
        self.assertFalse(panel.isFollowingBottom())
        self.assertFalse(panel.bottomJumpBar.isHidden())

        # New message while scrolled up must NOT force jump to bottom
        panel.addMessage(AssistantMessageRole.ASSISTANT, "新消息不应该强制跳底")
        _flush(30)
        self.assertEqual(bar.value(), 0)
        self.assertFalse(panel.isFollowingBottom())

        # Clicking jump button restores bottom follow
        panel.scrollToBottom(force=True)
        _flush()
        self.assertTrue(panel.isFollowingBottom())
        self.assertEqual(bar.value(), bar.maximum())
        self.assertTrue(panel.bottomJumpBar.isHidden())

        panel.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 10. Demo smoke & destruction / no-leak safety
    # ------------------------------------------------------------------
    def test_demo_smoke_and_destroy_no_leak(self):
        from examples.widgets.ai_assistant_demo import AIAssistantDemoWindow

        win = AIAssistantDemoWindow()
        win.show()
        _flush()

        win._handleSend("测试问题")
        _flush(160)
        win._handleStop(win._activeMsgId)
        win._triggerToolDemo()
        _flush(100)
        win._insertDiffDemo()
        win._insertApprovalDemo()
        win._toggleTheme()
        win.densityCombo.setCurrentIndex(0)
        _flush()
        win.densityCombo.setCurrentIndex(2)
        _flush()
        win._streamTimer.stop()
        win._toolTimer.stop()
        win.panel.clear()
        win.deleteLater()
        _flush()

        # Verify no dangling callbacks throw on theme/density changes after destroy
        setTheme(Theme.DARK)
        setDensity(DensityMode.COMPACT)
        _flush()
        setTheme(Theme.LIGHT)
        setDensity(DensityMode.STANDARD)
        _flush()

    # ------------------------------------------------------------------
    # 11. Review regressions (1.1-1.6, 2.1-2.6, 3)
    # ------------------------------------------------------------------
    def test_assistant_panel_edge_regressions(self):
        p = AssistantPanel()
        p.resize(520, 400)
        p.show()
        _flush()

        # 1.1 nested beginStream finalizes previous active stream (never stranded streaming)
        m1 = p.beginStream(prompt="one")
        self.assertTrue(p.appendStream("a", m1))
        m2 = p.beginStream(prompt="two")
        self.assertNotEqual(m1, m2)
        self.assertEqual(p.message(m1).status, "stopped")
        self.assertEqual(p.message(m1).content, "a")
        self.assertTrue(p.appendStream("b", m2))
        self.assertTrue(p.endStream(m2))
        self.assertEqual(p.state(), AssistantState.IDLE)
        p.clear()

        # 1.2 stale endStream / finishStop / failStream cannot corrupt active stream
        a1 = p.beginStream(prompt="a1")
        a2 = p.beginStream(prompt="a2")
        self.assertTrue(p.appendStream("x", a2))
        self.assertFalse(p.endStream(a1))
        self.assertFalse(p.finishStop(a1))
        self.assertFalse(p.failStream("boom", a1))
        self.assertEqual(p.state(), AssistantState.STREAMING)
        self.assertEqual(p.activeStreamId(), a2)
        self.assertTrue(p.appendStream("y", a2))
        self.assertTrue(p.endStream(a2))
        # Stale failStream when IDLE must not put panel in ERROR
        self.assertFalse(p.failStream("late", a2))
        self.assertEqual(p.state(), AssistantState.IDLE)
        p.clear()

        # 1.3 retryMessage rejects done / streaming messages
        done_msg = p.addMessage(AssistantMessageRole.ASSISTANT, "ok", status="done")
        retries = []
        p.retryRequested.connect(lambda mid, pr: retries.append(mid))
        self.assertFalse(p.retryMessage(done_msg.id))
        self.assertEqual(retries, [])
        s_id = p.beginStream(prompt="live")
        self.assertFalse(p.retryMessage(s_id))
        self.assertEqual(retries, [])
        p.endStream(s_id)
        p.clear()

        # 1.4 duplicate msg_id produces unique ids and matching row count
        u1 = p.addMessage(AssistantMessageRole.USER, "first", msg_id="dup")
        u2 = p.addMessage(AssistantMessageRole.ASSISTANT, "second", msg_id="dup")
        self.assertNotEqual(u1.id, u2.id)
        self.assertEqual(len(p._messageRows), 2)
        self.assertEqual(len({m.id for m in p.messages()}), 2)
        p.clear()

        # 1.5 sendMessage after ERROR leaves ERROR even without sync beginStream
        em = p.beginStream(prompt="err")
        p.failStream("timeout", em)
        self.assertEqual(p.state(), AssistantState.ERROR)
        p.sendMessage("follow-up")
        self.assertEqual(p.state(), AssistantState.IDLE)
        p.clear()

        # 1.6 citation link accent refreshes on theme switch + keyboard link flag
        cm = p.addMessage(
            AssistantMessageRole.ASSISTANT,
            "参考 [1]",
            citations=[CitationItem(index=1, title="文档", source="d.md")],
        )
        row = p._messageRows[cm.id]
        lbl = row._textLabelSources[0][0]
        self.assertTrue(bool(lbl.textInteractionFlags() & Qt.LinksAccessibleByKeyboard))
        light_html = lbl.text()
        setTheme(Theme.DARK)
        _flush()
        dark_html = lbl.text()
        self.assertNotEqual(light_html, dark_html)
        p.deleteLater()
        _flush()

    def test_diff_and_cards_review_regressions(self):
        # 2.1 plain multi-file unified diff without `diff --git`
        plain_multi = (
            "--- a/one.txt\n"
            "+++ b/one.txt\n"
            "@@ -1,1 +1,1 @@\n"
            "-old1\n"
            "+new1\n"
            "--- a/two.txt\n"
            "+++ b/two.txt\n"
            "@@ -1,1 +1,1 @@\n"
            "-old2\n"
            "+new2\n"
        )
        files = parseUnifiedDiff(plain_multi)
        self.assertEqual(len(files), 2)
        self.assertEqual([(f.display_path, f.added_count, f.deleted_count) for f in files], [
            ("one.txt", 1, 1),
            ("two.txt", 1, 1),
        ])

        # Content lines starting with -- / ++ inside an active hunk must not split files
        dash_content = (
            "--- a/doc.txt\n"
            "+++ b/doc.txt\n"
            "@@ -1,2 +1,2 @@\n"
            "--- old divider\n"
            "+++ new divider\n"
            " keep\n"
        )
        df = parseUnifiedDiff(dash_content)
        self.assertEqual(len(df), 1)
        self.assertEqual(df[0].added_count, 1)
        self.assertEqual(df[0].deleted_count, 1)

        # 2.2 & 2.3 DiffView dark file header refresh, deletion-only stats color, plain text paths
        tricky_diff = (
            "diff --git a/<b>bold.txt b/<b>bold.txt\n"
            "--- a/<b>bold.txt\n"
            "+++ b/<b>bold.txt\n"
            "@@ -1 +1 @@\n"
            "-old\n"
            "+new\n"
        )
        dv = DiffView(tricky_diff)
        dv.resize(600, 300)
        dv.show()
        _flush()
        self.assertEqual(dv.titleLabel.textFormat(), Qt.PlainText)
        self.assertEqual(dv._fileHeaderLabels[0].textFormat(), Qt.PlainText)
        light_hdr = dv._fileHeaderLabels[0].styleSheet()
        setTheme(Theme.DARK)
        _flush()
        dark_hdr = dv._fileHeaderLabels[0].styleSheet()
        self.assertNotEqual(light_hdr, dark_hdr)
        self.assertNotIn("#ebebeb", dark_hdr.lower())
        setTheme(Theme.LIGHT)
        _flush()
        dv.setDiff("@@ -1 +0,0 @@\n-del only\n")
        _flush()
        self.assertEqual(dv.stats(), (0, 1))
        self.assertNotIn("FluentLabelBase", dv.statsLabel.styleSheet())
        dv.deleteLater()
        _flush()

        # 2.4 SuggestionCardGroup GRID -> LIST clears stale column stretch
        group = SuggestionCardGroup([SuggestionItem(title="A"), SuggestionItem(title="B")], columns=2)
        group.resize(478, 240)
        group.show()
        _flush()
        w_grid = [c.width() for c in group.cards()]
        group.setLayoutMode(SuggestionLayout.LIST)
        _flush()
        w_list = [c.width() for c in group.cards()]
        self.assertGreater(w_list[0], w_grid[0] + 150)
        self.assertEqual(group.gridLayout.columnStretch(1), 0)
        group.deleteLater()
        _flush()

        # 2.5 SuggestionCard setEnabled refreshes label styles
        card = SuggestionCard(SuggestionItem(title="标题", description="描述"))
        card.resize(260, 90)
        card.show()
        _flush()
        enabled_styles = (card.titleLabel.styleSheet(), card.descLabel.styleSheet())
        card.setEnabled(False)
        _flush()
        disabled_styles = (card.titleLabel.styleSheet(), card.descLabel.styleSheet())
        self.assertNotEqual(enabled_styles, disabled_styles)
        card.setEnabled(True)
        _flush()
        self.assertEqual(card.titleLabel.styleSheet(), enabled_styles[0])
        card.deleteLater()
        _flush()

        # 2.6 ToolCallCard.updateState rejects invalid status with TypeError
        tc = ToolCallCard("t")
        with self.assertRaises(TypeError):
            tc.updateState(status="bogus")
        tc.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
