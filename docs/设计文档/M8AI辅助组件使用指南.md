# M8 AI 辅助组件使用指南

本文说明 M8 首版新增及增强的桌面端 AI 辅助组件，用于本地模拟流式输出、停止、失败重试、工具调用展示、代码复制、差异查看、审批确认与引用跳转。所有组件均 **不依赖 QWebEngine**，**不内置真实模型或网络调用**，**不引入 NumPy / Vispy 等硬依赖**。

## 1. 组件清单与公开导出

均可通过 `qfluentwidgets` 顶层导入（同时保持原有 `ChatMessageWidget`、`ChatConversationView`、`CodeBlockWidget`、`StreamingChatView` 兼容不变）：

| 组件 / 类型 | 说明 |
|---|---|
| `AssistantPanel`、`AssistantState`、`AssistantMessageRole`、`AssistantMessage` | 桌面端助手面板与流式状态机 |
| `ChatInput`、`SendShortcutMode` | 多行自适应输入框（IME 安全、快捷键可配、字数计数） |
| `SuggestionCard`、`SuggestionCardGroup`、`SuggestionItem`、`SuggestionLayout` | 建议提示卡片与列表/网格容器 |
| `ToolCallCard`、`ToolCallStatus` | 工具调用进度与输出折叠卡片 |
| `CodeBlock`（即增强后的 `CodeBlockWidget` 别名） | 复用既有代码块并增强复制反馈、主题密度适配与销毁清理 |
| `DiffView`、`DiffViewMode`、`DiffLineType`、`DiffLine`、`DiffHunk`、`DiffFile`、`parseUnifiedDiff` | 统一/并排差异查看与解析器 |
| `ApprovalCard`、`ApprovalStatus` | 审批确认卡片（风险标识、Diff 摘要、锁定、取消与超时） |
| `CitationView`、`CitationItem` | 编号引用列表与正文 `[N]` 高亮联动 |

## 2. AssistantPanel 流式状态机与接入协议

状态：`AssistantState.IDLE`、`STREAMING`、`STOPPING`、`ERROR`。

应用层通过信号或回调注入业务执行逻辑（发送、停止、重试）：

```python
from qfluentwidgets import AssistantPanel, AssistantMessageRole, CitationItem

panel = AssistantPanel(title="AI 助手")
panel.setSendHandler(lambda text: start_mock_stream(text))
panel.setStopHandler(lambda msg_id: cancel_and_finish(msg_id))
panel.setRetryHandler(lambda msg_id, prompt: start_mock_stream(prompt))

# 模拟流式
mid = panel.beginStream(prompt="你好")
panel.appendStream("这是第一段流式内容 [1]。", mid)
panel.setCitations([CitationItem(index=1, title="文档标题", source="docs/a.md")], mid)
panel.endStream(mid)

# 停止：保留已输出内容
panel.requestStop()   # 进入 STOPPING 并触发 stopRequested / stopHandler
panel.finishStop(mid) # 标记 stopped，回到 IDLE

# 失败与重试
panel.failStream("连接超时", mid)  # 进入 ERROR 并展示重试按钮
panel.retryMessage(mid)           # 触发 retryRequested / retryHandler
```

滚动策略：默认跟随到底部；当用户手动向上滚动超出阈值时暂停自动跳底并显示「回到底部」按钮，回到底部或点击按钮后恢复自动跟随。

键盘与无障碍：输入框聚焦时支持配置的发送快捷键；面板在 `STREAMING` 状态下按 `Esc` 可触发停止请求；主要区域与操作按钮均设置 `accessibleName` / `accessibleDescription`。

## 3. ChatInput 输入框

- `SendShortcutMode.ENTER`（默认）：`Enter` 发送，`Shift+Enter` 换行。
- `SendShortcutMode.CTRL_ENTER`：`Ctrl+Enter`（macOS 为 `Meta+Enter`）发送，`Enter` 换行。
- IME 组合输入安全：在 `inputMethodEvent` 检测到非空 `preeditString` 时禁止误触发发送。
- 长度限制与计数：默认 `maxLength=4000`，实时显示 `当前/上限`，超限时边框与计数切换错误语义色、触发 `limitExceeded` 信号并禁用发送（保留已粘贴文本不静默截断）。
- 忙碌/停止态：`setBusy(True)` 切换为停止按钮，`setStopping(True)` 禁用重复停止并将编辑器设为只读。

## 4. 卡片与查看组件

- **SuggestionCard / SuggestionCardGroup**：支持标题、描述、图标、标签与禁用态；点击或按 `Enter`/`Space` 发出 `clicked(SuggestionItem)` 与 `promptSelected(str)`；容器支持 `SuggestionLayout.LIST` 与 `SuggestionLayout.GRID`。
- **ToolCallCard**：展示 `PENDING` / `RUNNING` / `SUCCEEDED` / `FAILED` / `CANCELLED` 状态徽章、参数、实时追加输出、耗时与错误信息；支持折叠展开、长内容内部滚动与复制反馈。
- **CodeBlock / CodeBlockWidget**：复用既有 `chat.py` 实现，保留 `language()`、`code()`、`setCode()`、`copyCode()`、`copied` 信号；新增 `setLanguage()`、`setMaxLines()`、`isCopyFeedbackActive()`、复制「已复制」状态反馈与销毁断开主题监听。
- **DiffView**：支持 `parseUnifiedDiff(text)` 解析统一 diff 或传入结构化 `DiffFile`；支持统一/并排模式切换、文件头、新旧行号、hunk 折叠、增删行数统计 `stats()`、浅深主题高对比配色与复制反馈。
- **ApprovalCard**：展示标题、说明、风险等级徽章、详情或嵌入 `DiffView`；支持 `PENDING` / `APPROVED` / `REJECTED` / `EXPIRED` / `CANCELLED`；一旦决定、取消或超时即永久锁定并发出 `decided(status, reason)`。
- **CitationView**：展示编号引用项，点击或键盘 `Enter`/`Space` 发出 `citationClicked(CitationItem)` 与 `citationActivated(int)`；在 `AssistantPanel` 正文中点击 `[N]` 会同步高亮对应引用项。

## 5. 示例与首版边界

示例脚本：

```powershell
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/widgets/ai_assistant_demo.py
```

首版不包含：真实大模型/HTTP 调用、完整 Markdown 渲染引擎、消息持久化存储、多会话后端、QWebEngine 依赖或 M9 Gallery 集成。

## 6. 离屏回归测试

```powershell
$env:QT_QPA_PLATFORM='offscreen'
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m8_ai_assistant.py -v
```
