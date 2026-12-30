# coding:utf-8
"""Offline mock event replay engine and preset M16 scenarios (no network or model required)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from .coordinator import ConversationCoordinator
from .events import EventIngestResult, StreamEvent
from .models import (
    ApprovalRecord,
    AttachmentRef,
    ConversationMessage,
    ConversationRecord,
    MessageRole,
    SceneCitationRef,
    ToolCallRecord,
)


def loadEventsFromJson(path: Union[str, Path]) -> List[StreamEvent]:
    """Load replay events from a JSON file (array of event dicts or {'events': [...]})."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("events", [])
    elif isinstance(raw, list):
        items = raw
    else:
        raise ValueError("Replay JSON must be a list or an object with 'events'.")
    return [StreamEvent.fromDict(item) for item in items if isinstance(item, dict)]


def saveEventsToJson(events: Sequence[Union[StreamEvent, Dict[str, Any]]], path: Union[str, Path]) -> None:
    payload = [ev.toDict() if isinstance(ev, StreamEvent) else dict(ev) for ev in events]
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"version": 1, "events": payload}, ensure_ascii=False, indent=2), encoding="utf-8")


class MockEventReplayer:
    """Deterministic step-by-step or timed event replayer targeting ConversationCoordinator."""

    def __init__(
        self,
        coordinator: ConversationCoordinator,
        events: Sequence[Union[StreamEvent, Dict[str, Any]]],
    ):
        self.coordinator = coordinator
        self._events: List[StreamEvent] = [
            ev if isinstance(ev, StreamEvent) else StreamEvent.fromDict(ev)
            for ev in events
        ]
        self._cursor = 0
        self._results: List[EventIngestResult] = []
        self._qtTimer = None

    @property
    def total(self) -> int:
        return len(self._events)

    @property
    def cursor(self) -> int:
        return self._cursor

    @property
    def finished(self) -> bool:
        return self._cursor >= len(self._events)

    @property
    def results(self) -> List[EventIngestResult]:
        return list(self._results)

    def reset(self) -> None:
        self.stopPlayback()
        self._cursor = 0
        self._results.clear()

    def step(self) -> Optional[EventIngestResult]:
        if self.finished:
            return None
        ev = self._events[self._cursor]
        self._cursor += 1
        res = self.coordinator.ingestEvent(ev)
        self._results.append(res)
        return res

    def replayAll(self) -> List[EventIngestResult]:
        while not self.finished:
            self.step()
        return self.results

    def play(
        self,
        intervalMs: int = 40,
        *,
        onStep: Optional[Callable[[EventIngestResult], None]] = None,
        onDone: Optional[Callable[[], None]] = None,
    ) -> None:
        """Drive replay using a Qt QTimer (lazy-imports PySide6.QtCore)."""
        from PySide6.QtCore import QTimer

        self.stopPlayback()
        timer = QTimer()
        timer.setInterval(max(1, int(intervalMs)))

        def _tick():
            res = self.step()
            if res is not None and onStep is not None:
                onStep(res)
            if self.finished:
                self.stopPlayback()
                if onDone is not None:
                    onDone()

        timer.timeout.connect(_tick)
        self._qtTimer = timer
        timer.start()

    def stopPlayback(self) -> None:
        if self._qtTimer is not None:
            try:
                self._qtTimer.stop()
                self._qtTimer.deleteLater()
            except RuntimeError:
                pass
            self._qtTimer = None


# ----------------------------------------------------------------------
# Built-in preset scenarios
# ----------------------------------------------------------------------

SAMPLE_DIFF = """diff --git a/app/planner.py b/app/planner.py
--- a/app/planner.py
+++ b/app/planner.py
@@ -1,5 +1,7 @@
 def build_plan(steps):
-    return [s for s in steps]
+    result = []
+    for step in steps:
+        if step.get("enabled", True):
+            result.append(step)
+    return result
"""


def buildSampleEvents() -> List[Dict[str, Any]]:
    """Build a rich, JSON-serializable sample stream covering A/B/C features."""
    return [
        {
            "conversationId": "A",
            "messageId": "m-a-user-1",
            "attemptId": "u1",
            "sequence": 1,
            "kind": "user_message",
            "payload": {"text": "分析点云图层并生成过滤计划 [1]"},
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 1,
            "kind": "stream_start",
            "payload": {"prompt": "分析点云图层并生成过滤计划 [1]"},
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 2,
            "kind": "delta",
            "payload": {"text": "## 分析结论\n\n已读取 **scene-main** 的图层摘要 [1]。\n\n"},
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 3,
            "kind": "tool_call",
            "payload": {
                "callId": "tc-scan-1",
                "toolName": "scan_point_cloud",
                "status": "running",
                "arguments": {"sceneId": "scene-main", "layerId": "layer-ground"},
                "progress": 0.4,
                "progressText": "扫描地面点云分块 2/5",
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 4,
            "kind": "tool_progress",
            "payload": {
                "callId": "tc-scan-1",
                "status": "succeeded",
                "progress": 1.0,
                "progressText": "完成",
                "result": "共 128,400 个点，建议开启体素降采样。",
                "durationMs": 420,
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 5,
            "kind": "delta",
            "payload": {
                "text": "建议执行以下代码：\n\n```python\ndef filter_points(points, voxel=0.05):\n    return points[::2]\n```\n"
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 6,
            "kind": "approval_request",
            "payload": {
                "approvalId": "ap-filter-1",
                "revision": 1,
                "title": "应用计划过滤补丁",
                "description": "修改 app/planner.py 以跳过禁用的步骤。",
                "riskLevel": "medium",
                "diffText": SAMPLE_DIFF,
                "callId": "tc-scan-1",
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 7,
            "kind": "citation_set",
            "payload": {
                "citations": [
                    {
                        "index": 1,
                        "citationId": "cite-scene-1",
                        "title": "地面点云图层 ground",
                        "kind": "scene",
                        "sceneId": "scene-main",
                        "layerId": "layer-ground",
                        "revision": 2,
                        "cameraState": {"azimuth": 42, "elevation": 28, "distance": 12.5},
                        "snippet": "基准高度 Z=0.02m，已标记异常点 38 处。",
                    },
                    {
                        "index": 2,
                        "citationId": "cite-expired-2",
                        "title": "历史剖切图层（已过期）",
                        "kind": "layer",
                        "sceneId": "scene-main",
                        "layerId": "layer-legacy",
                        "revision": 1,
                        "expired": True,
                        "snippet": "修订号已落后，用于验证降级提示。",
                    },
                ]
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 8,
            "kind": "attachment_add",
            "payload": {
                "attachment": {
                    "attachmentId": "att-img-1",
                    "name": "ground_preview.png",
                    "mimeType": "image/png",
                    "sizeBytes": 24576,
                    "hostRefId": "mem://ground_preview",
                    "kind": "image",
                    "previewText": "内存预览图：地面点云俯视热力分布",
                }
            },
        },
        {
            "conversationId": "A",
            "messageId": "m-a-1",
            "attemptId": "r1",
            "sequence": 9,
            "kind": "complete",
            "payload": {},
        },
    ]


def buildInterleavedEvents() -> List[Dict[str, Any]]:
    """Build interleaved A/B event stream verifying isolation & attempt fencing."""
    return [
        {"conversationId": "A", "messageId": "mA1", "attemptId": "a-r1", "sequence": 1, "kind": "delta", "payload": {"text": "A-第一段 "}},
        {"conversationId": "B", "messageId": "mB1", "attemptId": "b-r1", "sequence": 1, "kind": "delta", "payload": {"text": "B-旧内容 "}},
        {"conversationId": "A", "messageId": "mA1", "attemptId": "a-r1", "sequence": 2, "kind": "delta", "payload": {"text": "A-第二段"}},
        {"conversationId": "A", "messageId": "mA1", "attemptId": "a-r1", "sequence": 2, "kind": "delta", "payload": {"text": "A-重复"}},
        {"conversationId": "A", "messageId": "mA1", "attemptId": "a-r1", "sequence": 3, "kind": "complete", "payload": {}},
    ]


def populateLongConversation(
    conv: ConversationRecord,
    count: int = 100,
    *,
    withCodeEvery: int = 10,
) -> List[ConversationMessage]:
    """Populate a ConversationRecord with ``count`` synthetic messages for virtualization tests."""
    conv.messages.clear()
    for i in range(count):
        is_user = (i % 2 == 0)
        mid = f"msg-{i:05d}"
        if is_user:
            content = f"第 {i + 1} 条用户问题：请总结第 {i // 2 + 1} 批扫描数据状态。"
        else:
            content = f"第 {i + 1} 条助手回复：已完成批次 {i // 2 + 1} 的统计与异常检查。"
            if withCodeEvery > 0 and i % withCodeEvery == 1:
                content += (
                    "\n\n```python\n"
                    f"def batch_{i}(items):\n"
                    f"    # 保留原始缩进与换行\n"
                    f"    return len(items) + {i}\n"
                    "```"
                )
        msg = ConversationMessage(
            messageId=mid,
            conversationId=conv.conversationId,
            role=MessageRole.USER if is_user else MessageRole.ASSISTANT,
            content=content,
            status="done",
            prompt=f"第 {i} 条问题" if not is_user else "",
        )
        if not is_user and i % 25 == 3:
            msg.toolCalls.append(
                ToolCallRecord(
                    callId=f"tc-{i}",
                    toolName="summarize_batch",
                    status="succeeded",
                    durationMs=45 + (i % 50),
                    progress=1.0,
                    result=f"batch {i} ok",
                    messageId=mid,
                    historical=True,
                )
            )
        if not is_user and i % 40 == 5:
            msg.citations.append(
                SceneCitationRef(
                    index=1,
                    citationId=f"cite-{i}",
                    title=f"批次 {i} 图层引用",
                    kind="layer",
                    sceneId="scene-bench",
                    layerId=f"layer-{i}",
                    revision=1,
                )
            )
        if not is_user and i % 50 == 7:
            msg.attachments.append(
                AttachmentRef(
                    attachmentId=f"att-{i}",
                    name=f"snapshot_{i}.png",
                    mimeType="image/png",
                    sizeBytes=4096 + i * 16,
                    kind="image",
                    previewText=f"内存缩略图 #{i}",
                )
            )
        if not is_user and i % 60 == 9:
            msg.approvals.append(
                ApprovalRecord(
                    approvalId=f"ap-{i}",
                    revision=1,
                    title=f"确认变更 #{i}",
                    riskLevel="low",
                    diffText=SAMPLE_DIFF,
                    status="approved",
                    locked=True,
                    messageId=mid,
                )
            )
        conv.messages.append(msg)
    return conv.messages
