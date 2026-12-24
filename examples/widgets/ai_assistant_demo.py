# coding:utf-8
"""
M8 AI 辅助组件模拟流式集成示例（无真实模型/网络调用，无 WebEngine 依赖）。

运行方式（从仓库根目录执行）:
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/widgets/ai_assistant_demo.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    ApprovalStatus,
    AssistantMessageRole,
    AssistantPanel,
    AssistantState,
    CitationItem,
    ComboBox,
    DensityMode,
    DiffViewMode,
    FluentIcon,
    PushButton,
    SemanticColor,
    SuggestionItem,
    Theme,
    ToolCallStatus,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
    setDensity,
    setTheme,
)


SAMPLE_DIFF = """diff --git a/app/service.py b/app/service.py
--- a/app/service.py
+++ b/app/service.py
@@ -1,6 +1,8 @@
 def calculate_total(items):
-    total = 0
+    total = 0.0
     for item in items:
-        total += item["price"]
+        if item.get("enabled", True):
+            total += float(item["price"])
     return round(total, 2)
"""

SAMPLE_CITATIONS = [
    CitationItem(
        index=1,
        title="Windows 11 Fluent Design 色彩系统",
        source="docs/fluent2/01_color.md",
        snippet="浅色与深色模式无缝切换，语义色与文本对比度至少 4.5:1。",
    ),
    CitationItem(
        index=2,
        title="项目分析与开发规划 - M8 AI 辅助",
        source="docs/项目分析与开发规划.md",
        snippet="用模拟消息验证流式、停止、失败重试、引用和确认。",
    ),
]


class AIAssistantDemoWindow(QWidget):
    """演示 M8 AI 辅助组件的完整交互流程。"""

    def __init__(self):
        super().__init__()
        self.setObjectName("AIAssistantDemoWindow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("M8 AI 辅助组件示例（模拟流式）")
        self.resize(960, 720)

        self._streamChunks = []
        self._streamIndex = 0
        self._activeMsgId = None
        self._simulateError = False
        self._toolCard = None
        self._toolStep = 0

        self._streamTimer = QTimer(self)
        self._streamTimer.setInterval(120)
        self._streamTimer.timeout.connect(self._onStreamTick)

        self._toolTimer = QTimer(self)
        self._toolTimer.setInterval(350)
        self._toolTimer.timeout.connect(self._onToolTick)

        self.rootLayout = QVBoxLayout(self)
        self.rootLayout.setContentsMargins(12, 12, 12, 12)
        self.rootLayout.setSpacing(8)

        # Toolbar
        self.toolbar = QWidget(self)
        self.toolbar.setObjectName("demoToolbar")
        self.toolbarLayout = QHBoxLayout(self.toolbar)
        self.toolbarLayout.setContentsMargins(8, 6, 8, 6)
        self.toolbarLayout.setSpacing(8)

        self.themeBtn = PushButton("切换深/浅主题", self.toolbar)
        self.themeBtn.clicked.connect(self._toggleTheme)

        self.densityCombo = ComboBox(self.toolbar)
        self.densityCombo.addItem("紧凑 (Compact)", userData=DensityMode.COMPACT)
        self.densityCombo.addItem("标准 (Standard)", userData=DensityMode.STANDARD)
        self.densityCombo.addItem("宽松 (Comfortable)", userData=DensityMode.COMFORTABLE)
        self.densityCombo.setCurrentIndex(1)
        self.densityCombo.currentIndexChanged.connect(self._onDensityChanged)

        self.demoFailBtn = PushButton("模拟失败流", self.toolbar)
        self.demoFailBtn.clicked.connect(self._triggerFailStream)

        self.demoToolBtn = PushButton("模拟工具调用", self.toolbar)
        self.demoToolBtn.clicked.connect(self._triggerToolDemo)

        self.demoDiffBtn = PushButton("插入差异视图", self.toolbar)
        self.demoDiffBtn.clicked.connect(self._insertDiffDemo)

        self.demoApprovalBtn = PushButton("插入审批卡片", self.toolbar)
        self.demoApprovalBtn.clicked.connect(self._insertApprovalDemo)

        self.statusLabel = QLabel("就绪（纯本地模拟）", self.toolbar)
        self.statusLabel.setObjectName("demoStatusLabel")

        self.toolbarLayout.addWidget(self.themeBtn)
        self.toolbarLayout.addWidget(self.densityCombo)
        self.toolbarLayout.addWidget(self.demoFailBtn)
        self.toolbarLayout.addWidget(self.demoToolBtn)
        self.toolbarLayout.addWidget(self.demoDiffBtn)
        self.toolbarLayout.addWidget(self.demoApprovalBtn)
        self.toolbarLayout.addStretch(1)
        self.toolbarLayout.addWidget(self.statusLabel)

        suggestions = [
            SuggestionItem(
                id="sum",
                title="说明 Fluent 主题规范",
                description="返回带引用编号与代码的模拟流式回答",
                prompt="请说明 Fluent 主题色彩与对比度规范",
                icon=FluentIcon.CHAT,
                tags=("规范", "引用"),
            ),
            SuggestionItem(
                id="diff",
                title="审查金额计算补丁",
                description="演示 DiffView 统一/并排对比与审批流程",
                prompt="请审查 calculate_total 的过滤修改补丁",
                icon=FluentIcon.CODE,
                tags=("Diff", "审批"),
            ),
        ]

        self.panel = AssistantPanel(
            self,
            title="AI 辅助工作台（模拟）",
            suggestions=suggestions,
        )
        self.panel.setSendHandler(self._handleSend)
        self.panel.setStopHandler(self._handleStop)
        self.panel.setRetryHandler(self._handleRetry)
        self.panel.suggestionSelected.connect(
            lambda item: self.statusLabel.setText(f"已选建议：{item.title}")
        )
        self.panel.citationClicked.connect(
            lambda item: self.statusLabel.setText(f"已点击引用 [{item.index}] {item.title}")
        )
        self.panel.approvalDecided.connect(
            lambda aid, st, reason: self.statusLabel.setText(f"审批 {aid}：{st.value}（{reason}）")
        )
        self.panel.codeCopied.connect(
            lambda _txt: self.statusLabel.setText("已复制到剪贴板")
        )
        self.panel.stateChanged.connect(self._onStateChanged)

        self.rootLayout.addWidget(self.toolbar)
        self.rootLayout.addWidget(self.panel, 1)

        self._dark = False
        designTokens.subscribe(self, self._applyTheme)
        self._applyTheme()

    def _applyTheme(self):
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.rootLayout.setContentsMargins(spacing + 4, spacing + 4, spacing + 4, spacing + 4)
        self.rootLayout.setSpacing(spacing)
        self.toolbarLayout.setSpacing(spacing)
        self.setStyleSheet(
            f"QWidget#AIAssistantDemoWindow {{ background-color: {base}; }}"
            f"QWidget#demoToolbar {{"
            f" background-color: {surface}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"QLabel#demoStatusLabel {{ color: {sec}; background: transparent; }}"
        )

    def _toggleTheme(self):
        self._dark = not self._dark
        setTheme(Theme.DARK if self._dark else Theme.LIGHT)
        self.statusLabel.setText("当前主题：深色" if self._dark else "当前主题：浅色")

    def _onDensityChanged(self, _idx: int):
        mode = self.densityCombo.currentData()
        if mode is not None:
            setDensity(mode)
            self.statusLabel.setText(f"当前密度：{mode.value}")

    def _onStateChanged(self, state: AssistantState):
        self.statusLabel.setText(f"助手状态：{state.value}")

    def _handleSend(self, text: str):
        self._startMockStream(prompt=text, fail_midway=False)

    def _handleStop(self, msg_id: str):
        self._streamTimer.stop()
        self.panel.finishStop(msg_id)
        self.statusLabel.setText("已停止流式输出（保留已完成内容）")

    def _handleRetry(self, _msg_id: str, prompt: str):
        self._startMockStream(prompt=prompt or "重试请求", fail_midway=False)

    def _startMockStream(self, prompt: str, fail_midway: bool):
        self._streamTimer.stop()
        self._simulateError = fail_midway
        self._streamChunks = [
            f"已收到请求：{prompt}\n\n",
            "Fluent 2 要求浅色与深色模式均保持高可读性 [1]。",
            "当前 M8 仅做本地模拟流式与交互验证 [2]。\n\n",
            "```python\ndef greeting(name: str) -> str:\n",
            "    return f'你好，{name}！'\n```\n",
            "你可以点击右上角复制代码，或点击正文中的 [1]、[2] 定位引用。",
        ]
        self._streamIndex = 0
        self._activeMsgId = self.panel.beginStream(prompt=prompt)
        self._streamTimer.start()

    def _onStreamTick(self):
        if not self._activeMsgId:
            self._streamTimer.stop()
            return
        if self._simulateError and self._streamIndex == 2:
            self._streamTimer.stop()
            self.panel.failStream("模拟网络中断：连接超时 (504)", self._activeMsgId)
            self._activeMsgId = None
            return
        if self._streamIndex < len(self._streamChunks):
            self.panel.appendStream(self._streamChunks[self._streamIndex], self._activeMsgId)
            self._streamIndex += 1
        else:
            self._streamTimer.stop()
            self.panel.setCitations(SAMPLE_CITATIONS, self._activeMsgId)
            self.panel.endStream(self._activeMsgId)
            self._activeMsgId = None

    def _triggerFailStream(self):
        if self.panel.state() in (AssistantState.STREAMING, AssistantState.STOPPING):
            return
        self.panel.addMessage(AssistantMessageRole.USER, "模拟一次会在中途失败的请求")
        self._startMockStream("模拟一次会在中途失败的请求", fail_midway=True)

    def _triggerToolDemo(self):
        self._toolTimer.stop()
        self._toolStep = 0
        self._toolCard = self.panel.addToolCall(
            "run_unit_tests",
            status=ToolCallStatus.PENDING,
            arguments={"suite": "tests/test_m8_ai_assistant.py", "offscreen": True},
            expanded=True,
        )
        self._toolTimer.start()

    def _onToolTick(self):
        if self._toolCard is None:
            self._toolTimer.stop()
            return
        self._toolStep += 1
        if self._toolStep == 1:
            self._toolCard.updateState(status=ToolCallStatus.RUNNING, durationMs=180)
            self._toolCard.appendOutput("收集测试用例...\n")
        elif self._toolStep == 2:
            self._toolCard.appendOutput("执行状态机与交互断言...\n")
            self._toolCard.setDurationMs(640)
        else:
            self._toolCard.updateState(
                status=ToolCallStatus.SUCCEEDED,
                durationMs=1120,
            )
            self._toolCard.appendOutput("全部通过（模拟结果）。")
            self._toolTimer.stop()

    def _insertDiffDemo(self):
        self.panel.addDiff(SAMPLE_DIFF, mode=DiffViewMode.UNIFIED)

    def _insertApprovalDemo(self):
        self.panel.addApproval(
            "应用金额过滤补丁",
            "请确认是否将以下 diff 变更写入 app/service.py（模拟操作，无实际落盘）。",
            riskLevel="medium",
            diff=SAMPLE_DIFF,
            timeoutMs=30000,
        )


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    win = AIAssistantDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
