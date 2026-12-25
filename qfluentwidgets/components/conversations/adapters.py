# coding:utf-8
"""Presentation adapters bridging ConversationCoordinator to Native, Web, and M8 AssistantPanel views."""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from .coordinator import ConversationCoordinator, CoordinatorNotification
from .models import ConversationMessage, ConversationRecord, MessageRole


class ConversationViewAdapter:
    """Base interface for view adapters subscribed to the active conversation only."""

    def __init__(self, coordinator: ConversationCoordinator):
        self.coordinator = coordinator
        self._attached = False

    def attach(self) -> None:
        if not self._attached:
            self._attached = True
            self.coordinator.subscribeView(self.onNotification)
            active = self.coordinator.activeConversation()
            if active is not None:
                self.renderConversation(active)

    def detach(self) -> None:
        if self._attached:
            self._attached = False
            self.coordinator.unsubscribeView(self.onNotification)

    def onNotification(self, note: CoordinatorNotification) -> None:
        raise NotImplementedError

    def renderConversation(self, record: ConversationRecord) -> None:
        raise NotImplementedError

    def renderedRawText(self, messageId: str) -> str:
        raise NotImplementedError


class NativeConversationAdapter(ConversationViewAdapter):
    """Connects ConversationCoordinator to a VirtualMessageList."""

    def __init__(self, coordinator: ConversationCoordinator, messageList):
        super().__init__(coordinator)
        self.messageList = messageList
        self._renderedTexts: Dict[str, str] = {}

    def onNotification(self, note: CoordinatorNotification) -> None:
        if note.kind == "switched" and isinstance(note.data, ConversationRecord):
            self.renderConversation(note.data)
            return
        if note.kind == "deleted":
            if not self.coordinator.activeConversationId():
                self.messageList.clear()
                self._renderedTexts.clear()
            return
        if note.kind == "message_added" and isinstance(note.data, ConversationMessage):
            self._renderedTexts[note.data.messageId] = note.data.content
            self.messageList.appendMessage(note.data)
            return
        if note.kind == "message_updated" and isinstance(note.data, ConversationMessage):
            self._renderedTexts[note.data.messageId] = note.data.content
            self.messageList.updateMessage(note.data)

    def renderConversation(self, record: ConversationRecord) -> None:
        self._renderedTexts = {m.messageId: m.content for m in record.messages}
        self.messageList.setMessages(
            record.messages,
            anchor=record.scrollAnchor,
            selectedMessageId=record.selectedMessageId,
        )

    def renderedRawText(self, messageId: str) -> str:
        return self._renderedTexts.get(messageId, "")


class WebConversationAdapter(ConversationViewAdapter):
    """Adapter for M8/chat_web StreamingChatView (lazy-imports WebEngine only when needed).

    Pass a lightweight ``webView`` mock implementing ``appendMessage``, ``beginStream``,
    ``appendStream``, ``endStream``, and ``clear`` to verify identical final text
    without loading PySide6 WebEngine.
    """

    def __init__(
        self,
        coordinator: ConversationCoordinator,
        webView: Optional[Any] = None,
        *,
        lazyCreateWebEngine: bool = False,
    ):
        super().__init__(coordinator)
        self._webView = webView
        if self._webView is None and lazyCreateWebEngine:
            from ..chat_web.streaming_chat_view import StreamingChatView

            self._webView = StreamingChatView()
        self._streamingIds: set[str] = set()
        self._buffers: Dict[str, str] = {}
        self._lastSeenContent: Dict[str, str] = {}

    def webView(self) -> Optional[Any]:
        return self._webView

    def onNotification(self, note: CoordinatorNotification) -> None:
        if note.kind == "switched" and isinstance(note.data, ConversationRecord):
            self.renderConversation(note.data)
            return
        if note.kind == "deleted":
            if not self.coordinator.activeConversationId():
                self._clearView()
            return
        if note.kind == "message_added" and isinstance(note.data, ConversationMessage):
            self._pushAdded(note.data)
            return
        if note.kind == "message_updated" and isinstance(note.data, ConversationMessage):
            self._pushUpdated(note.data)

    def renderConversation(self, record: ConversationRecord) -> None:
        self._clearView()
        for msg in record.messages:
            self._pushAdded(msg)

    def _clearView(self) -> None:
        self._streamingIds.clear()
        self._buffers.clear()
        self._lastSeenContent.clear()
        if self._webView is not None:
            self._webView.clear()

    def _pushAdded(self, msg: ConversationMessage) -> None:
        if msg.status == "streaming":
            self._streamingIds.add(msg.messageId)
            self._buffers[msg.messageId] = msg.content
            self._lastSeenContent[msg.messageId] = msg.content
            if self._webView is not None:
                self._webView.beginStream(role=msg.role.value, msg_id=msg.messageId)
                if msg.content:
                    self._webView.appendStream(msg.messageId, msg.content)
        else:
            self._buffers[msg.messageId] = msg.content
            self._lastSeenContent[msg.messageId] = msg.content
            if self._webView is not None:
                self._webView.appendMessage(msg.role.value, msg.content, msg_id=msg.messageId)

    def _pushUpdated(self, msg: ConversationMessage) -> None:
        mid = msg.messageId
        prev = self._lastSeenContent.get(mid, "")
        curr = msg.content
        if mid not in self._streamingIds and msg.status == "streaming":
            # Retry started a fresh attempt on the same message id
            self._streamingIds.add(mid)
            self._buffers[mid] = ""
            prev = ""
            if self._webView is not None:
                if hasattr(self._webView, "removeMessage"):
                    self._webView.removeMessage(mid)
                self._webView.beginStream(role=msg.role.value, msg_id=mid)

        if curr.startswith(prev):
            delta = curr[len(prev):]
        else:
            # Content reset (e.g., retry), resync cleanly
            delta = curr
            self._buffers[mid] = ""
            if self._webView is not None:
                if hasattr(self._webView, "removeMessage"):
                    self._webView.removeMessage(mid)
                self._webView.beginStream(role=msg.role.value, msg_id=mid)

        if delta and mid in self._streamingIds:
            self._buffers[mid] = self._buffers.get(mid, "") + delta
            if self._webView is not None:
                self._webView.appendStream(mid, delta)
        elif curr != self._buffers.get(mid):
            self._buffers[mid] = curr

        self._lastSeenContent[mid] = curr

        if msg.status in ("done", "stopped", "error") and mid in self._streamingIds:
            self._streamingIds.discard(mid)
            if self._webView is not None:
                self._webView.endStream(mid)

    def renderedRawText(self, messageId: str) -> str:
        return self._buffers.get(messageId, "")


class SingleSessionFallbackAdapter:
    """Export/rollback helper preserving original records into M8 AssistantPanel."""

    @staticmethod
    def exportToAssistantPanel(record: ConversationRecord, panel) -> None:
        """Populate an M8 AssistantPanel from a ConversationRecord without losing raw text."""
        from ..widgets.assistant_panel import AssistantMessageRole

        role_map = {
            MessageRole.USER: AssistantMessageRole.USER,
            MessageRole.ASSISTANT: AssistantMessageRole.ASSISTANT,
            MessageRole.TOOL: AssistantMessageRole.TOOL,
            MessageRole.SYSTEM: AssistantMessageRole.SYSTEM,
        }
        panel.clear()
        for msg in record.messages:
            status = msg.status if msg.status in ("done", "stopped", "error") else "stopped"
            cites = [c.toCitationItem() for c in msg.citations]
            panel.addMessage(
                role_map.get(msg.role, AssistantMessageRole.ASSISTANT),
                msg.content,
                status=status,
                error=msg.error,
                prompt=msg.prompt,
                citations=cites,
                msg_id=msg.messageId,
                metadata=dict(msg.metadata),
            )
