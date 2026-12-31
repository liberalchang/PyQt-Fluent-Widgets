# coding:utf-8
"""Preview UI language context and English localization helper for screenshots.

The unified Gallery previews are authored in Chinese by default. Screenshot
capture can switch the active preview language to ``en`` and run
``localize_widget_tree_en`` so the same live Qt widgets render English UI text
without touching the Chinese defaults used by the desktop Gallery and tests.
"""

from __future__ import annotations

from contextlib import contextmanager
import re
from typing import Dict, Iterator, List, Tuple

_LANGUAGE = "zh"


def get_preview_language() -> str:
    return _LANGUAGE


def set_preview_language(lang: str) -> None:
    global _LANGUAGE
    _LANGUAGE = "en" if str(lang).lower().startswith("en") else "zh"


def preview_language() -> str:
    return _LANGUAGE


def is_english() -> bool:
    return _LANGUAGE == "en"


def t(zh: str, en: str) -> str:
    return en if _LANGUAGE == "en" else zh


@contextmanager
def preview_language_context(lang: str) -> Iterator[None]:
    old = _LANGUAGE
    set_preview_language(lang)
    try:
        yield
    finally:
        set_preview_language(old)


EN_TEXT: Dict[str, str] = {
    # ---------------- common preview chrome ----------------
    "NumberBox 数值输入": "NumberBox Numeric Input",
    "支持范围限制、步进与小数位数。": "Range limits, stepping, and decimal precision.",
    "当前值：42 / 3.14": "Current: 42 / 3.14",
    "整数：": "Integer:",
    "浮点：": "Decimal:",
    "UnitSpinBox 单位换算": "UnitSpinBox Unit Conversion",
    "切换单位时自动按系数换算并保持 baseValue() 一致。": "Switching units converts automatically while keeping baseValue() consistent.",
    "PathPicker 路径选择": "PathPicker Path Selection",
    "支持文件/目录模式、过滤、清空与存在性校验。": "File/folder modes, filters, clear action, and existence validation.",
    "三维资源 (*.pcd *.stl *.ply *.glb *.png)": "3D assets (*.pcd *.stl *.ply *.glb *.png)",
    "请选择或输入本地路径…": "Select or type a local path…",
    "当前路径：未选择": "Current path: none",
    "未选择": "none",
    "ChatInput 对话输入": "ChatInput Conversation Input",
    "支持 Enter / Ctrl+Enter 发送模式、字数限制与流式停止态。": "Enter / Ctrl+Enter send modes, length limits, and streaming stop state.",
    "输入问题，Enter 发送 / Shift+Enter 换行…": "Ask a question, Enter to send / Shift+Enter for newline…",
    "输入消息…": "Type a message…",
    "最近发送：暂无": "Last sent: none",
    "切换流式停止态": "Toggle streaming stop state",
    "点击表头进行三态排序（降序 / 升序 / 恢复默认顺序），UserRole 与稀疏行数据完整保留。": "Click headers to cycle sorting (descending / ascending / source order); UserRole and sparse rows are preserved.",
    "提示：选中任意行可核对 UserRole 未在排序后丢失。": "Tip: select any row to verify UserRole survives sorting.",
    "名称": "Name",
    "大小(KB)": "Size (KB)",
    "大小": "Size",
    "修改时间": "Modified",
    "状态": "Status",
    "已就绪": "Ready",
    "同步中": "Syncing",
    "已锁定": "Locked",
    "异常": "Error",
    "主机": "Host",
    "端口": "Port",
    "超时": "Timeout",
    "启用 TLS": "Enable TLS",
    "日志级别": "Log Level",
    "连接": "Connection",
    "高级": "Advanced",
    "数量": "Count",
    "启用只读": "Enable Read-only",
    "锁定原因": "Lock Reason",
    "必填：请输入名称": "Required: enter a name",
    "必填": "Required",
    "校验提交": "Validate & Submit",
    "重置": "Reset",
    "校验通过！": "Validation passed!",
    "存在必填项未填写，已定位错误。": "Required fields are missing; focused the first error.",
    "TopNavigationBar 轻量模式与响应式折叠": "TopNavigationBar Light Mode & Responsive Folding",
    "默认保持卡片模式（card）；开启 light 后以底部指示条为主、弱化选中背景。拖动滑块模拟窗口宽度。": "Card mode stays the default; light mode emphasizes a bottom indicator and softens selection background. Drag the slider to simulate width.",
    "样式：": "Style:",
    "轻量模式 (light)": "Light mode (light)",
    "卡片模式 (card - 默认)": "Card mode (card - default)",
    "模拟宽度：": "Simulated width:",
    "860 px（显示文字）": "860 px (text visible)",
    "仅图标+提示": "icons + tooltips",
    "显示文字": "text visible",
    "概览": "Overview",
    "数据管理": "Data Manager",
    "三维视图": "3D View",
    "系统设置": "Settings",
    "当前样式：light · 当前项：data · 键盘：Tab 进入后 ←/→ 移动、Enter 激活": "Style: light · Item: data · Keyboard: Tab to focus, ←/→ to move, Enter to activate",
    "CommandBar 命令栏与响应式溢出": "CommandBar & Responsive Overflow",
    "共享 Qt QAction，宽窗口显示图标与文字，窄窗口收入更多菜单并避免孤立分隔符。": "Shares real Qt QActions; wide widths show icon+text, narrow widths overflow into More without orphan separators.",
    "点击任意命令查看触发记录…": "Click any command to see its trigger log…",
    "新建": "New",
    "保存": "Save",
    "刷新": "Refresh",
    "重命名": "Rename",
    "删除": "Delete",
    "高级设置": "Advanced Settings",
    "关于": "About",
    "触发命令：新建": "Triggered: New",
    "触发命令：保存": "Triggered: Save",
    "触发命令：刷新": "Triggered: Refresh",
    "触发命令：重命名": "Triggered: Rename",
    "触发命令：删除": "Triggered: Delete",
    "触发溢出命令：高级设置": "Triggered overflow: Advanced Settings",
    "触发溢出命令：关于": "Triggered overflow: About",
    "CommandManager / CommandPalette": "CommandManager / CommandPalette",
    "单一真实 QAction 同步菜单、快捷键与命令搜索面板。": "One real QAction drives menus, shortcuts, and the command search palette.",
    "已注册 4 条命令，点击下方按钮或直接搜索执行。": "4 commands registered; click a button or search to execute.",
    "新建工程": "New Project",
    "打开文件": "Open File",
    "适配三维视角": "Fit 3D View",
    "切换深浅主题": "Toggle Theme",
    "文件": "File",
    "视图": "View",
    "外观": "Appearance",
    "打开命令面板": "Open Command Palette",
    "通过管理器执行「适配三维视角」": "Run \"Fit 3D View\" via manager",
    "AdaptiveGridLayout：随容器宽度自动切换列数（等高卡片）。": "AdaptiveGridLayout: column count adapts to container width with equal-height cards.",
    "响应式自适应单元": "Responsive adaptive cell",
    "选择左侧条目查看详情。": "Select an item on the left to view details.",
    "主工作区内容（支持左右/上下四向停靠与标签合并）": "Main workspace (four-way docking and tab merging)",
    "图层面板": "Layers",
    "属性面板": "Properties",
    "左侧停靠区": "Left dock area",
    "右侧停靠区": "Right dock area",
    "正常数据内容已就绪。": "Content is ready.",
    "正常": "Content",
    "加载中": "Loading",
    "空态": "Empty",
    "错误": "Error",
    "离线": "Offline",
    "暂无数据": "No data",
    "当前列表为空。": "The current list is empty.",
    "加载失败": "Load failed",
    "请点击重试恢复。": "Click retry to recover.",
    "StatusBadge / Tag / StatusBar": "StatusBadge / Tag / StatusBar",
    "语义状态徽标、可关闭/可勾选标签与底部状态栏。": "Semantic status badges, closable/checkable tags, and a bottom status bar.",
    "就绪": "Ready",
    "进行中": "In progress",
    "警告": "Warning",
    "默认": "Neutral",
    "5 个图层 · 5 个可见 · 就绪": "5 layers · 5 visible · Ready",
    "在线": "Online",
    "示例测距：2 点 · 5.000 m": "Example measurement: 2 points · 5.000 m",
    "添加测距点": "Add Point",
    "清除测距": "Clear Measurement",
    "统一管理 ECharts 实例生命周期（已修复 P2-01 注销信号泄漏）。": "Unified ECharts lifecycle management (P2-01 unregister leak fixed).",
    "Liber 组件月度示例趋势": "Liber Component Monthly Demo Trend",
    "回归用例": "Regression Cases",
    "WebEngine 可用": "WebEngine ready",
    "缺少 WebEngine（已降级）": "WebEngine missing (degraded)",
    "当前运行于离屏环境，已跳过 Chromium 子进程挂载以保证稳定与秒开；桌面环境下点击下方按钮可挂载真实 EChartsWidget。": "Running offscreen: Chromium auto-mount is skipped for stability. On desktop, click the button to mount a real EChartsWidget.",
    "WebEngine 环境就绪，点击按钮可挂载真实 ECharts 交互图表。": "WebEngine is ready; click the button to mount a real interactive ECharts chart.",
    "挂载真实 EChartsWidget": "Mount real EChartsWidget",
    "已挂载 EChartsWidget": "EChartsWidget mounted",
    "已挂载 EChartsWidget、注册到 ChartManager 并应用示例配置。": "Mounted EChartsWidget, registered it with ChartManager, and applied the demo option.",
    "挂载 EChartsWidget 失败：": "Failed to mount EChartsWidget: ",
    "AI 助手（模拟流式）": "AI Assistant (Simulated Streaming)",
    "请简要说明 M9 补齐内容": "Briefly summarize the M9 additions",
    "已补齐：\n1. 统一桌面 Gallery 与文档站元数据同步\n2. 3.1 文件管理组合页（分页 + 筛选 + 状态切换）\n3. `ScenePropertyPanel` 三维图层属性双向联动": "Completed:\n1. Unified desktop Gallery and docs-site metadata sync\n2. 3.1 File Manager composite page (paging + filters + state switching)\n3. `ScenePropertyPanel` two-way 3D layer property binding",
    "总结规划 3.1": "Summarize Plan 3.1",
    "回顾表格与导航改进要点": "Review table and navigation improvements",
    "请总结规划 3.1 改进要点": "Summarize Plan 3.1 improvements",
    "检查属性联动": "Check property binding",
    "说明 ScenePropertyPanel 同步机制": "Explain ScenePropertyPanel sync",
    "请说明 ScenePropertyPanel": "Explain ScenePropertyPanel",
    "更新文档站导航": "Update docs-site navigation",
    "向 docs/site/index.html 与 app.js 写入 M9 分组入口。": "Write the M9 group entry into docs/site/index.html and app.js.",
    "项目分析与开发规划": "Project Analysis & Development Plan",
    "docs/项目分析与开发规划.md": "docs/Project-Analysis-and-Plan.md",
    "3.1 / 4.2 规划说明": "3.1 / 4.2 planning notes",
    "Vispy 多格式三维场景组件方案": "Vispy Multi-format 3D Scene Plan",
    "docs/Vispy多格式三维场景组件方案.md": "docs/Vispy-Multi-format-3D-Scene.md",
    "2.3 界面与属性面板": "2.3 UI and property panel",
    "按图标名搜索（如 HOME / EDIT / PLUS / ARROW）…": "Search icon names (e.g. HOME / EDIT / PLUS / ARROW)…",
    "上一页": "Previous",
    "下一页": "Next",
    "点击任意图标可复制枚举名": "Click any icon to copy its enum name",
    "LabelLineEdit（前后缀标签输入框）": "LabelLineEdit (prefix/suffix input)",
    "输入域名": "Enter domain",
    "ClickableSlider / ToolTipSlider": "ClickableSlider / ToolTipSlider",
    "当前颜色：#009faa": "Current color: #009faa",
    "选择主色调": "Choose accent color",
    "CircleColorPicker（预设色环）": "CircleColorPicker (preset ring)",
    "ColorPalette（调色板）": "ColorPalette (swatches)",
    "TopNavigationBar（card 默认 / light 轻量对比）": "TopNavigationBar (card default vs light)",
    "首页": "Home",
    "数据": "Data",
    "设置": "Settings",
    "启动独立 TopNavigationFluentWindow 示例": "Launch standalone TopNavigationFluentWindow demo",
    "TopNavigationFluentWindow 示例": "TopNavigationFluentWindow Demo",
    "顶部导航首页": "Top Navigation Home",
    "顶部导航数据页": "Top Navigation Data",
    "Drawer 容器演示区（点击按钮滑出抽屉）": "Drawer container stage (click buttons to slide drawers)",
    "左侧抽屉": "Left Drawer",
    "右侧抽屉": "Right Drawer",
    "可放置导航或过滤条件。": "Place navigation or filters here.",
    "可放置属性或日志详情。": "Place properties or log details here.",
    "收起": "Close",
    "打开左侧 Drawer": "Open Left Drawer",
    "打开右侧 Drawer": "Open Right Drawer",
    "启动独立 DrawerWindow": "Launch standalone DrawerWindow",
    "FluentHybridWindow / HybridSplashScreen": "FluentHybridWindow / HybridSplashScreen",
    "基于 QML 标题栏/动效启动屏与 QWidget 内容页混合的窗口框架（QmlSplashScreen 为别名）。点击下方按钮可在独立窗口体验。": "Hybrid desktop framework combining a QML title bar/splash with QWidget content (QmlSplashScreen is an alias). Click below to try a standalone window.",
    "当前环境 QtQuick 与 QML 资源已就绪。": "QtQuick and QML resources are ready.",
    "启动 FluentHybridWindow 示例": "Launch FluentHybridWindow demo",
    "FluentHybridWindow 示例": "FluentHybridWindow Demo",
    "Hybrid 首页内容": "Hybrid Home Content",
    "当前窗口由 QML 标题栏、QML 侧栏与 QWidget 内容页混合构成，可点击右上角灯泡或侧栏切换。": "This window mixes a QML title bar/sidebar with QWidget content pages; use the sidebar or title-bar bulb to switch.",
    "Hybrid 设置内容": "Hybrid Settings Content",
    "深浅主题会在 QML 标题栏/侧栏与 QWidget 内容页之间自动同步。": "Light/dark themes stay in sync across the QML chrome and QWidget content.",
    "已打开 FluentHybridWindow 独立窗口。": "Opened a standalone FluentHybridWindow.",
    "置顶 FluentHybridWindow 示例": "Raise FluentHybridWindow demo",
    "点击菜单项查看动作触发反馈": "Click a menu item to see action feedback",
    "文件(&F)": "File(&F)",
    "编辑(&E)": "Edit(&E)",
    "视图(&V)": "View(&V)",
    "打开": "Open",
    "撤销": "Undo",
    "重做": "Redo",
    "偏好设置": "Preferences",
    "全屏": "Fullscreen",
    "已触发：文件 → 新建": "Triggered: File → New",
    "已触发：编辑 → 撤销": "Triggered: Edit → Undo",
    "已触发：视图 → 刷新": "Triggered: View → Refresh",
    "FluentSplitter（带折叠按钮/样式）": "FluentSplitter (collapse buttons / themed handle)",
    "DragOnlySplitter（极简拖拽手柄）": "DragOnlySplitter (minimal drag handle)",
    "左侧导航": "Left Navigation",
    "主工作区": "Main Workspace",
    "属性检查": "Inspector",
    "日志输出": "Log Output",
    "控制台": "Console",
    "点击任意命令按钮测试响应": "Click any command button to test it",
    "编辑": "Edit",
    "分享": "Share",
    "ResponsiveCommandBar（自动溢出）": "ResponsiveCommandBar (auto overflow)",
    "MovableCommandBar（可拖拽排序）": "MovableCommandBar (drag to reorder)",
    "请选择工具按钮": "Choose a tool button",
    "选择": "Select",
    "直线": "Line",
    "矩形": "Rectangle",
    "圆形": "Circle",
    "多边形": "Polygon",
    "放大": "Zoom In",
    "StreamingChatView 占位区（点击下方按钮后挂载 WebEngine 视图）": "StreamingChatView placeholder (click below to mount the WebEngine view)",
    "挂载 StreamingChatView": "Mount StreamingChatView",
    "检测到离屏环境，点击下方按钮可手动挂载 StreamingChatView。": "Offscreen detected; click below to manually mount StreamingChatView.",
    "点击按钮挂载 StreamingChatView（WebEngine Markdown / KaTeX 流式渲染）。": "Click the button to mount StreamingChatView (WebEngine Markdown / KaTeX streaming).",
    "StreamingChatView 已挂载并写入示例消息。": "StreamingChatView mounted with sample messages.",
    "挂载失败：": "Mount failed: ",
    "请展示原生纯 Qt 对话控件。": "Show the native pure-Qt chat controls.",
    "以下是 `ChatConversationView` 内的代码块示例：": "Here is a code block inside `ChatConversationView`:",
    "ChatBubble 气泡组件": "ChatBubble component",
    "复制": "Copy",
    "复制代码": "Copy code",
    "已复制": "Copied",
    "菜单栏": "MenuBar",

    # ---------------- ScenePropertyPanel / PropertyGrid ----------------
    "原始外观": "Original",
    "单色覆盖": "Solid Override",
    "高度伪彩": "Height Map",
    "强度伪彩": "Intensity Map",
    "原始 RGB": "Original RGB",
    "顶点色": "Vertex Color",
    "矩阵无效，已锁定只读": "Invalid matrix; locked read-only",
    "包含投影分量，无法分解为 TRS，已锁定只读": "Projective component; cannot decompose to TRS; locked read-only",
    "缩放退化（接近 0），已锁定只读": "Degenerate scale (~0); locked read-only",
    "检测到剪切矩阵，无法无损分解为 TRS，已锁定只读": "Shear matrix detected; cannot losslessly decompose to TRS; locked read-only",
    "检测到镜像/负行列式矩阵，无法分解为正缩放 TRS，已锁定只读": "Mirror/negative determinant matrix detected; cannot decompose to positive TRS; locked read-only",
    "无": "None",
    "是": "Yes",
    "否": "No",
    "属性": "Properties",
    "图层属性面板": "Layer Properties",
    "定位并适配选中图层": "Fit the selected layer",
    "定位选中图层": "Fit selected layer",
    "恢复原始材质与颜色": "Restore original material and color",
    "恢复材质": "Restore Material",
    "重置位置/旋转/缩放": "Reset position/rotation/scale",
    "重置变换": "Reset Transform",
    "未选择图层": "No layer selected",
    "加载并在左侧选择一个图层以查看和编辑其属性。": "Load a layer and select it on the left to view and edit its properties.",
    "搜索图层属性…": "Search layer properties…",
    "图层信息": "Layer Info",
    "图层 ID": "Layer ID",
    "来源": "Source",
    "格式": "Format",
    "警告信息": "Warnings",
    "渲染后端": "Render Backend",
    "源坐标轴": "Source Axes",
    "坐标与边界": "Coordinates & Bounds",
    "目标坐标轴": "Target Axes",
    "已轴向转换": "Axis Converted",
    "世界包围盒": "World Bounds",
    "世界尺寸": "World Size",
    "可见性": "Visible",
    "显示": "Display",
    "着色模式": "Color Mode",
    "输入有效十六进制颜色（回车或失焦提交，保留当前透明度）。": "Enter a valid hex color (commit on Enter or blur; alpha is preserved).",
    "点大小": "Point Size",
    "位置 X": "Position X",
    "位置 Y": "Position Y",
    "位置 Z": "Position Z",
    "变换": "Transform",
    "旋转 X": "Rotation X",
    "旋转 Y": "Rotation Y",
    "旋转 Z": "Rotation Z",
    "缩放 X": "Scale X",
    "缩放 Y": "Scale Y",
    "缩放 Z": "Scale Z",
    "搜索属性名称…": "Search property names…",
    "常规": "General",
    "开": "On",
    "关": "Off",
    "已展开": "expanded",
    "已收起": "collapsed",
    "未找到匹配属性": "No matching properties",
    "请调整搜索关键词或清除搜索条件。": "Adjust the search query or clear it.",
    "清除搜索": "Clear Search",

    # ---------------- SceneViewerPage / LayerPanel / overlays ----------------
    "加载五类样例": "Load Five Samples",
    "分块点云": "Chunked Point Cloud",
    "适配可见": "Fit Visible",
    "顶视": "Top",
    "前视": "Front",
    "侧视": "Side",
    "自由": "Free",
    "高度着色": "Height Color",
    "示例测距": "Demo Measure",
    "清除测距": "Clear Measure",
    "清空场景": "Clear Scene",
    "降级模式（无 Vispy）": "Degraded (no Vispy)",
    "Vispy 渲染": "Vispy Render",
    "降级": "Degraded",
    "图层": "Layers",
    "暂无图层": "No layers",
    "打开文件或加载合成样例后，可在此控制显隐、顺序与定位。": "Open files or load synthetic samples to control visibility, order, and fit here.",
    "清除全部图层": "Clear all layers",
    "0 个图层 · 0 个可见": "0 layers · 0 visible",
    "顶": "Top",
    "底": "Bottom",
    "前": "Front",
    "后": "Back",
    "右": "Right",
    "左": "Left",
    "高程 Z": "Elevation Z",
    "强度": "Intensity",
    "标量": "Scalar",

    # ---------------- AI cards / assistant / chat ----------------
    "用户": "User",
    "助手": "Assistant",
    "工具": "Tool",
    "系统": "System",
    "等待中": "Pending",
    "运行中": "Running",
    "成功": "Succeeded",
    "失败": "Failed",
    "已取消": "Cancelled",
    "待处理": "Pending",
    "已批准": "Approved",
    "已拒绝": "Rejected",
    "已过期": "Expired",
    "批准执行": "Approve",
    "拒绝": "Reject",
    "参数": "Arguments",
    "输出": "Output",
    "低风险": "Low risk",
    "中风险": "Medium risk",
    "高风险": "High risk",
    "引用来源": "References",
    "引用来源 (2)": "References (2)",
    "引用来源 (1)": "References (1)",
    "重试": "Retry",
    "正在思考…": "Thinking…",
    "生成中…": "Generating…",
    "已停止": "Stopped",
    "流式输出中": "Streaming",
    "回到底部": "Back to bottom",
    "清空会话": "Clear conversation",
    "重试该消息": "Retry this message",
    "解释代码": "Explain code",
    "分析当前选中模块": "Analyze the selected module",
    "请解释 ScenePropertyPanel": "Explain ScenePropertyPanel",
    "工具调用": "Tool call",
    "已折叠": "collapsed",

    # ---------------- DiffView / DataGrid / StateView / PathPicker ----------------
    "差异对比": "Diff",
    "差异视图": "Diff view",
    "差异统计": "Diff stats",
    "并排视图": "Split View",
    "统一视图": "Unified View",
    "暂无差异内容": "No diff to display",
    "二进制文件已变更（不展示文本差异）": "Binary file changed (text diff hidden)",
    "当前列表为空，可先新增或导入记录。": "The list is empty; add or import records first.",
    "未找到匹配结果": "No matching results",
    "请调整筛选关键词或清除筛选条件。": "Adjust the filter query or clear filters.",
    "搜索筛选…": "Filter…",
    "列设置": "Columns",
    "清除筛选": "Clear Filter",
    "恢复默认顺序（清除排序）": "Reset sort order",
    "恢复默认列": "Restore default columns",
    "正常内容": "Content",
    "空状态": "Empty",
    "无权限": "No permission",
    "正在加载...": "Loading...",
    "请稍候，正在获取数据。": "Please wait while data loads.",
    "当前没有可显示的内容。": "Nothing to display.",
    "发生错误，请稍后重试。": "Something went wrong; try again later.",
    "网络已断开": "Network disconnected",
    "请检查网络连接后重试。": "Check your network connection and retry.",
    "无访问权限": "Access denied",
    "当前账号没有查看此内容的权限。": "This account cannot view this content.",
    "浏览": "Browse",
    "浏览文件": "Browse File",
    "浏览文件夹": "Browse Folder",
    "选择保存位置": "Choose save location",
    "清除路径": "Clear path",
    "路径选择": "Path Picker",
    "请选择路径": "Select a path",
    "文件不存在": "File does not exist",
    "路径不是文件": "Path is not a file",
    "文件夹不存在": "Folder does not exist",
    "路径不是文件夹": "Path is not a folder",
    "不能选择已有文件夹作为保存路径": "Cannot use an existing folder as the save path",
    "目标路径不存在": "Target path does not exist",
    "目标文件夹不存在": "Target folder does not exist",
    "数值": "Value",
    "单位": "Unit",

    # ---------------- DrawingView ----------------
    "选择颜色": "Choose color",
    "发送消息": "Send message",
    "停止生成": "Stop generating",
    "清空输入": "Clear input",
    "增加": "Increase",
    "减少": "Decrease",
    "清除": "Clear",
    "关闭": "Close",
    "复制差异": "Copy diff",
    "复制调用详情": "Copy call details",
    "复制工具调用详情": "Copy tool call details",
    "清空会话": "Clear conversation",
    "定位并适配此图层（Enter）": "Fit this layer (Enter)",
    "上移图层": "Move layer up",
    "下移图层": "Move layer down",
    "移除图层（Delete）": "Remove layer (Delete)",
    "切换图层显隐（空格）": "Toggle layer visibility (Space)",
    "未选择项": "No item selected",
    "请从左侧列表中选择一项以查看详情": "Select an item in the list on the left to view details",
    "切换为浮动窗口": "Float window",
    "关闭（可从视图菜单重新打开）": "Close (reopen from the View menu)",
    "停靠回主窗口": "Dock back to main window",
    "关闭停靠面板": "Close dock panel",
    "必填项": "Required field",
    "为必填项": " is required",
    "输入无效": "Invalid input",
    "空闲": "Idle",
    "Enter 发送 · Shift+Enter 换行": "Enter to send · Shift+Enter for newline",
    "Ctrl+Enter 发送 · Enter 换行": "Ctrl+Enter to send · Enter for newline",
    "已补齐：<br>1. 统一桌面 Gallery 与文档站元数据同步<br>2. 3.1 文件管理组合页（分页 + 筛选 + 状态切换）<br>3. `ScenePropertyPanel` 三维图层属性双向联动": "Completed:<br>1. Unified desktop Gallery and docs-site metadata sync<br>2. 3.1 File Manager composite page (paging + filters + state switching)<br>3. `ScenePropertyPanel` two-way 3D layer property binding",
    "当前三维相机坐标轴方向（红 X / 绿 Y / 蓝 Z）": "Current 3D camera axis directions (red X / green Y / blue Z)",
    "点击立方体面切换顶/前/侧/后/左/底视角，按 R 恢复自由视角": "Click a cube face to switch Top/Front/Side/Back/Left/Bottom view; press R to reset",
    "当前视角下对应的世界长度比例尺": "World scale bar for the current view",
    "清空全部图层": "Clear all layers",
    "已修改（点击右侧恢复默认）": "Modified (click the reset button to restore default)",
    "光标模式": "Cursor Mode",
    "移动模式": "Move Mode",
    "描边:": "Stroke:",
    "点大小:": "Point size:",
    "点颜色:": "Point color:",
    "线条:": "Line:",
    "填充:": "Fill:",
    "添加端点": "Show handles",
    "点": "Point",
    "线条工具": "Line tool",
    "形状工具": "Shape tool",
    "多段线": "Polyline",
    "贝塞尔曲线": "Bezier curve",
    "椭圆": "Ellipse",
    "缩放": "Scale",
}

EN_FRAGMENTS: Dict[str, str] = {
    "示例点云": "point_cloud",
    "示例立方体": "cube",
    "彩色三棱锥": "pyramid",
    "组合模型": "composite",
    "参考标定图": "reference",
    "示例点": "point_cloud",
    "示例立": "cube",
    "彩色三": "pyramid",
    "组合模": "composite",
    "参考标": "reference",
    "（点击复制）": " (click to copy)",
    "格式：": "Format: ",
    "来源：": "Source: ",
    "图层 ID：": "Layer ID: ",
    "对象数：": "objects: ",
    "坐标：": "Axes: ",
    "（已转换）": " (converted)",
    "（对象数：": " (objects: ",
    "警告：": "Warnings: ",
    "错误：": "Error: ",
    "运行于降级模式（未安装 Vispy）": "Running in degraded mode (Vispy not installed)",
    "恢复默认值：": "Reset to default: ",
    "当前样式：": "Style: ",
    "当前项：": "Item: ",
    "文字可见：": "text visible: ",
    "键盘：Tab 进入后 ←/→ 移动、Enter 激活": "Keyboard: Tab to focus, ←/→ to move, Enter to activate",
    "显示值：": "Display: ",
    "· 基准值：": " · Base: ",
    "触发溢出命令：": "Triggered overflow: ",
    "触发命令：": "Triggered: ",
    "执行命令：": "Executed: ",
    "当前工具：": "Current tool: ",
    "当前路径：": "Current path: ",
    "当前值：": "Current: ",
    "最近发送：": "Last sent: ",
    "已复制：": "Copied: ",
    "已触发：文件 → ": "Triggered: File → ",
    "已触发：编辑 → ": "Triggered: Edit → ",
    "已触发：视图 → ": "Triggered: View → ",
    "启动失败：": "Launch failed: ",
    "挂载失败：": "Mount failed: ",
    "已启动：": "Launched: ",
    "当前颜色：": "Current color: ",
    "详情：": "Details: ",
    "在窄屏下自动切换为单页下钻视图。": "Automatically switches to single-pane drill-down on narrow widths.",
}


EN_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"^(\d+) 个图层 · (\d+) 个可见 · 后端 (.+)$"), r"\1 layers · \2 visible · Backend \3"),
    (re.compile(r"^(\d+) 个图层 · (\d+) 个可见$"), r"\1 layers · \2 visible"),
    (re.compile(r"^(\d+) px（([^）]*)）$"), r"\1 px (\2)"),
    (re.compile(r"^卡片 #(\d+)$"), r"Card #\1"),
    (re.compile(r"^(\d+) 项$"), r"\1 items"),
    (re.compile(r"^已选 (\d+) 项$"), r"Selected \1"),
    (re.compile(r"^(\d+)/(\d+) · (\d+) 个$"), r"\1/\2 · \3 icons"),
    (re.compile(r"^(\d+) 个$"), r"\1 icons"),
    (re.compile(r"^(\d+) 个文件变更$"), r"\1 file changes"),
    (re.compile(r"^引用来源 \((\d+)\)$"), r"References (\1)"),
    (re.compile(r"^(\d+) 条：(.+)$"), r"\1 warning(s): \2"),
    (re.compile(r"^已改 (\d+)$"), r"Modified \1"),
    (re.compile(r"^已勾选 (\d+) 项 · 已选中 (\d+) 项$"), r"Checked \1 · Selected \2"),
    (re.compile(r"^已选中 (\d+) 项$"), r"Selected \1"),
    (re.compile(r"^显示 (\d+) / (\d+) 条$"), r"Showing \1 / \2"),
    (re.compile(r"^共 (\d+) 条$"), r"\1 rows"),
    (re.compile(r"^当前行 (\d+) UserRole = (.+)$"), r"Current row \1 UserRole = \2"),
    (re.compile(r"^测距：(\d+) 点 · (.+)$"), r"Distance: \1 points · \2"),
    (re.compile(r"^分块加载中：(.+)$"), r"Chunked loading: \1"),
    (re.compile(r"^分块加载 (\d+)% \((.+)/(.+)\) · (.+)$"), r"Chunked loading \1% (\2/\3) · \4"),
    (re.compile(r"^分块完成 (.+) · (.+) 点 · 首块 (.+) ms$"), r"Chunked load complete \1 · \2 points · first chunk \3 ms"),
    (re.compile(r"^分块首块到达 \((.+) ms，非已呈现帧\) · (.+)$"), r"First chunk arrived (\1 ms, not presented yet) · \2"),
    (re.compile(r"^分块失败 (.+): (.+)$"), r"Chunked load failed \1: \2"),
    (re.compile(r"^已复制：(.+)$"), r"Copied: \1"),
    (re.compile(r"^恢复默认值：(.+)$"), r"Reset to default: \1"),
    (re.compile(r"^(\d+) 子网格 · (\d+) 面$"), r"\1 submeshes · \2 faces"),
    (re.compile(r"^(\d+) 点$"), r"\1 points"),
    (re.compile(r"^(\d+) 面$"), r"\1 faces"),
]


def translate_text_en(text: str) -> str:
    """Translate a Chinese UI text to English using exact entries, patterns and fragments."""
    if not text:
        return text
    if text in EN_TEXT:
        return EN_TEXT[text]
    stripped = text.strip()
    if stripped in EN_TEXT:
        start = text.find(stripped)
        return f"{text[:start]}{EN_TEXT[stripped]}{text[start + len(stripped):]}"
    out = text
    for pat, repl in EN_PATTERNS:
        m = pat.match(out)
        if m:
            return m.expand(repl)
    changed = True
    fragments = sorted(EN_FRAGMENTS.items(), key=lambda kv: -len(kv[0]))
    while changed:
        changed = False
        for zh, en in fragments:
            if zh in out:
                out = out.replace(zh, en)
                changed = True
    if out != text:
        return out
    for zh, en in sorted(EN_TEXT.items(), key=lambda kv: -len(kv[0])):
        if len(zh) >= 4 and zh in out:
            out = out.replace(zh, en)
    return out


def _has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def _set_if_translated(obj, getter, setter) -> None:
    try:
        old = getter()
    except Exception:
        return
    if not isinstance(old, str) or not old:
        return
    new = translate_text_en(old)
    if new != old:
        prev = None
        try:
            if hasattr(obj, "blockSignals"):
                prev = obj.blockSignals(True)
            setter(new)
        except Exception:
            pass
        finally:
            if prev is not None:
                try:
                    obj.blockSignals(prev)
                except Exception:
                    pass


def _translate_tree_item(item, column: int = 0) -> None:
    if item is None:
        return
    for i in range(item.columnCount()):
        _set_if_translated(item, lambda c=i: item.text(c), lambda text, c=i: item.setText(c, text))
    for i in range(item.childCount()):
        child = item.child(i)
        if child is not None:
            _translate_tree_item(child, column)


def localize_widget_tree_en(root) -> None:
    """Translate Qt texts in ``root``'s object tree to English in place."""
    from PySide6.QtCore import QLocale, QObject
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (
        QAbstractButton,
        QComboBox,
        QLabel,
        QLineEdit,
        QListWidget,
        QMenu,
        QPlainTextEdit,
        QTabBar,
        QTableWidget,
        QTextEdit,
        QTreeWidget,
        QWidget,
    )

    en_locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
    widgets = [root] + list(root.findChildren(QWidget))
    objects = [root] + list(root.findChildren(QObject))
    for obj in objects:
        try:
            if isinstance(obj, QWidget):
                obj.setLocale(en_locale)
        except Exception:
            pass

    # QActions are often parentless or reachable only through widget.actions()/CommandButton.action()
    all_actions = [o for o in objects if isinstance(o, QAction)]
    for w in widgets:
        try:
            for act in w.actions():
                if isinstance(act, QAction) and act not in all_actions:
                    all_actions.append(act)
        except Exception:
            pass
        try:
            action_fn = getattr(w, "action", None)
            if callable(action_fn):
                act = action_fn()
                if isinstance(act, QAction) and act not in all_actions:
                    all_actions.append(act)
        except Exception:
            pass
        try:
            menu_fn = getattr(w, "menu", None)
            if callable(menu_fn):
                menu = menu_fn()
                for act in getattr(menu, "actions", lambda: [])():
                    if isinstance(act, QAction) and act not in all_actions:
                        all_actions.append(act)
        except Exception:
            pass
    for act in all_actions:
        try:
            _set_if_translated(act, act.text, act.setText)
            _set_if_translated(act, act.toolTip, act.setToolTip)
            _set_if_translated(act, act.statusTip, act.setStatusTip)
        except Exception:
            continue

    for obj in objects:
        try:
            if isinstance(obj, QWidget):
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            if isinstance(obj, QAction):
                _set_if_translated(obj, obj.text, obj.setText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
                _set_if_translated(obj, obj.statusTip, obj.setStatusTip)
            elif isinstance(obj, QMenu):
                _set_if_translated(obj, obj.title, obj.setTitle)
            elif isinstance(obj, QLabel):
                _set_if_translated(obj, obj.text, obj.setText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            elif isinstance(obj, QAbstractButton):
                _set_if_translated(obj, obj.text, obj.setText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            elif isinstance(obj, QLineEdit):
                _set_if_translated(obj, obj.placeholderText, obj.setPlaceholderText)
                _set_if_translated(obj, obj.text, obj.setText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            elif isinstance(obj, QComboBox):
                for i in range(obj.count()):
                    old = obj.itemText(i)
                    new = translate_text_en(old)
                    if new != old:
                        obj.setItemText(i, new)
                _set_if_translated(obj, obj.placeholderText, obj.setPlaceholderText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            elif isinstance(obj, QTabBar):
                for i in range(obj.count()):
                    old = obj.tabText(i)
                    new = translate_text_en(old)
                    if new != old:
                        obj.setTabText(i, new)
            elif isinstance(obj, QTableWidget):
                for r in range(obj.rowCount()):
                    for c in range(obj.columnCount()):
                        it = obj.item(r, c)
                        if it is not None:
                            _set_if_translated(it, it.text, it.setText)
                for c in range(obj.columnCount()):
                    it = obj.horizontalHeaderItem(c)
                    if it is not None:
                        _set_if_translated(it, it.text, it.setText)
                for r in range(obj.rowCount()):
                    it = obj.verticalHeaderItem(r)
                    if it is not None:
                        _set_if_translated(it, it.text, it.setText)
            elif isinstance(obj, QListWidget):
                for i in range(obj.count()):
                    it = obj.item(i)
                    if it is not None:
                        _set_if_translated(it, it.text, it.setText)
            elif isinstance(obj, QTreeWidget):
                for i in range(obj.topLevelItemCount()):
                    _translate_tree_item(obj.topLevelItem(i))
                for c in range(obj.columnCount()):
                    it = obj.headerItem(c)
                    if it is not None:
                        _set_if_translated(it, it.text, it.setText)
            elif isinstance(obj, (QPlainTextEdit, QTextEdit)):
                old = obj.toPlainText()
                if old and _has_cjk(old):
                    stripped = old.strip()
                    if stripped in EN_TEXT:
                        obj.setPlainText(EN_TEXT[stripped])
                    else:
                        new = translate_text_en(old)
                        if new != old:
                            obj.setPlainText(new)
                _set_if_translated(obj, obj.placeholderText, obj.setPlaceholderText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            elif hasattr(obj, "text") and hasattr(obj, "setText") and callable(getattr(obj, "text")) and callable(getattr(obj, "setText")):
                _set_if_translated(obj, obj.text, obj.setText)
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
        except Exception:
            continue

    for obj in widgets:
        try:
            name = type(obj).__name__
            if name == "CommandPalette" and hasattr(obj, "setLanguage"):
                obj.setLanguage("en")
            if name == "FluentDataGrid" and hasattr(obj, "_refreshFooter"):
                obj._refreshFooter()
            if name == "DiffView" and hasattr(obj, "_refreshModeButton"):
                obj._refreshModeButton()
            action_fn = getattr(obj, "action", None)
            if callable(action_fn):
                act = action_fn()
                if isinstance(act, QAction):
                    _set_if_translated(act, act.text, act.setText)
                    _set_if_translated(act, act.toolTip, act.setToolTip)
            if name in ("CommandButton", "ToolPanelButton", "MenuBarItem") and hasattr(obj, "setText"):
                old = obj.text() if callable(getattr(obj, "text", None)) else ""
                if isinstance(old, str) and old:
                    new = translate_text_en(old)
                    if new != old:
                        obj.setText(new)
        except Exception:
            continue
    # Translate LayerPanel row caches so later resize/elide keeps English text.
    for obj in widgets:
        try:
            if hasattr(obj, "_name") and isinstance(getattr(obj, "_name"), str):
                obj._name = translate_text_en(obj._name)
            if hasattr(obj, "_meta_text") and isinstance(getattr(obj, "_meta_text"), str):
                obj._meta_text = translate_text_en(obj._meta_text)
            if hasattr(obj, "_update_elided_text") and callable(obj._update_elided_text) and type(obj).__name__ == "_LayerRowWidget":
                obj._update_elided_text()
        except Exception:
            continue
    # Re-translate text-bearing widgets and tooltips once after stateful refreshes above.
    for obj in widgets:
        try:
            if isinstance(obj, QWidget):
                _set_if_translated(obj, obj.toolTip, obj.setToolTip)
            if isinstance(obj, QLabel):
                _set_if_translated(obj, obj.text, obj.setText)
            elif isinstance(obj, QAbstractButton):
                _set_if_translated(obj, obj.text, obj.setText)
            elif isinstance(obj, QLineEdit):
                _set_if_translated(obj, obj.placeholderText, obj.setPlaceholderText)
                _set_if_translated(obj, obj.text, obj.setText)
            elif isinstance(obj, QComboBox):
                for i in range(obj.count()):
                    old = obj.itemText(i)
                    new = translate_text_en(old)
                    if new != old:
                        prev = obj.blockSignals(True)
                        try:
                            obj.setItemText(i, new)
                        finally:
                            obj.blockSignals(prev)
                    if obj.itemText(i) != new and not _has_cjk(new):
                        prev = obj.blockSignals(True)
                        try:
                            obj.setItemText(i, new)
                        finally:
                            obj.blockSignals(prev)
            elif isinstance(obj, QTabBar):
                for i in range(obj.count()):
                    old = obj.tabText(i)
                    new = translate_text_en(old)
                    if new != old:
                        obj.setTabText(i, new)
            elif isinstance(obj, (QPlainTextEdit, QTextEdit)):
                _set_if_translated(obj, obj.placeholderText, obj.setPlaceholderText)
            elif hasattr(obj, "text") and hasattr(obj, "setText") and callable(getattr(obj, "text")) and callable(getattr(obj, "setText")):
                _set_if_translated(obj, obj.text, obj.setText)
        except Exception:
            continue


def collect_cjk_texts(root, *, visible_only: bool = True) -> List[str]:
    """Collect remaining texts containing CJK characters from a preview widget tree."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (
        QAbstractButton,
        QComboBox,
        QLabel,
        QLineEdit,
        QListWidget,
        QMenu,
        QPlainTextEdit,
        QTabBar,
        QTableWidget,
        QTextEdit,
        QTreeWidget,
        QWidget,
    )

    found: List[str] = []

    def add(text: str) -> None:
        if isinstance(text, str) and _has_cjk(text):
            found.append(text)

    def walk_item(it) -> None:
        if it is None:
            return
        for c in range(it.columnCount()):
            add(it.text(c))
        for i in range(it.childCount()):
            walk_item(it.child(i))

    widgets = [root] + list(root.findChildren(QWidget))
    for w in widgets:
        if visible_only and not w.isVisible():
            continue
        add(w.toolTip())
        if isinstance(w, QLabel):
            add(w.text())
        elif isinstance(w, QAbstractButton):
            add(w.text())
        elif isinstance(w, QLineEdit):
            add(w.placeholderText())
            add(w.text())
        elif isinstance(w, QComboBox):
            for i in range(w.count()):
                add(w.itemText(i))
        elif isinstance(w, QTabBar):
            for i in range(w.count()):
                add(w.tabText(i))
        elif isinstance(w, QTableWidget):
            for c in range(w.columnCount()):
                it = w.horizontalHeaderItem(c)
                if it is not None:
                    add(it.text())
            for r in range(w.rowCount()):
                for c in range(w.columnCount()):
                    it = w.item(r, c)
                    if it is not None:
                        add(it.text())
        elif isinstance(w, QListWidget):
            for i in range(w.count()):
                it = w.item(i)
                if it is not None:
                    add(it.text())
        elif isinstance(w, QTreeWidget):
            for i in range(w.topLevelItemCount()):
                walk_item(w.topLevelItem(i))
        elif isinstance(w, (QPlainTextEdit, QTextEdit)):
            add(w.placeholderText())
            add(w.toPlainText())
        elif hasattr(w, "text") and callable(getattr(w, "text")) and hasattr(w, "setText"):
            t = w.text()
            if isinstance(t, str):
                add(t)
        for act in w.actions():
            if isinstance(act, QAction):
                add(act.text())
                add(act.toolTip())
        if isinstance(w, QMenu):
            add(w.title())

    seen = set()
    unique: List[str] = []
    for s in found:
        if s not in seen:
            seen.add(s)
            unique.append(s)
    return unique
