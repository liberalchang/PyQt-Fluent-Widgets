# coding:utf-8
"""Render zh/en per-widget screenshots for every docs-site manifest control.

Reads ``docs/site/widget-screenshot-manifest.json`` and writes one independent
PNG per control and language:
- ``docs/site/assets/widgets/<category>/<id>.png``      (Chinese, default)
- ``docs/site/assets/en/widgets/<category>/<id>.png``   (English)

Resolution order per control:
1. Dedicated FluentKit visual preview factory
   (``examples.liber_gallery.widget_shot_previews``) including visual demos for
   data models, enums, managers and helper APIs.
2. Curated Liber Gallery preview target (``gallery_navigation`` item matched by
   id / display name / alias).
3. Direct fluentkit widget instance (resolved from the public export or the
   widget's documented ``importPath``) for simple visual controls.

Code-block / metadata representative panels are not used: every control must
resolve to a real FluentKit-rendered visual interface, otherwise rendering
fails loudly.

Native Windows Qt rendering is enforced on Windows; the offscreen plugin in
this environment renders missing glyphs as tofu. Output is RGB PNG flattened
onto the docs-site light surface, with a uniform card shell and canonical
width (1000 px standard / 1200 px wide composite pages).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SITE_DIR = REPO_ROOT / "docs" / "site"
MANIFEST_PATH = SITE_DIR / "widget-screenshot-manifest.json"
REPORT_PATH = SITE_DIR / "widget-screenshots-report.json"
ASSET_DIMS_PATH = SITE_DIR / "asset-dims.js"

if sys.platform == "win32" and __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ.setdefault("QT_SCALE_FACTOR", "1")
os.environ.setdefault("PYTHONUTF8", "1")

WIDTH_STANDARD = 1000
WIDTH_WIDE = 1200
MIN_HEIGHT = 260
MAX_HEIGHT = 900
WIDE_HEIGHT = 760
SURFACE_BG = "#f5f7fa"

ORIGIN_LABEL = {
    "official": ("官方", "Official"),
    "pro": ("PRO", "PRO"),
    "enhanced": ("增强", "Enhanced"),
    "custom": ("二开", "Custom"),
}

WIDE_ITEM_IDS = {
    "top-navigation-window",
    "file-manager-page",
    "scene-viewer-page",
    "assistant-panel",
    "vispy-2d-3d-drawing",
}
DEDICATED_WIDE_IDS = {
    "ConversationWorkspace",
    "ConversationCoordinator",
    "MockEventReplayer",
    "SceneProject",
}
WIDE_FACTORIES = {
    "top_navigation_window",
    "file_manager_page",
    "scene_viewer_page",
    "assistant_panel",
    "hybrid_window",
    "drawer_window",
    "echarts_chart",
    "chat_streaming_web",
    "chat_native",
    "command_bar_variants",
    "tool_panel",
    "extra_icons",
    "ai_cards_diff",
    "fluent_splitter",
}
COMPACT_DEDICATED_IDS = {
    "FluentTitleBar",
    "MSFluentTitleBar",
    "SplitTitleBar",
    "FluentWidgetTitleBar",
    "FluentTitleBarButton",
    "FluentWidget",
    "MediaPlayer",
    "MediaPlayerBase",
    "MediaPlayBarBase",
    "MediaPlayBarButton",
    "VolumeView",
    "GraphicsVideoItem",
}

# Supplemental English translations for common preview chrome strings that are
# not yet present in preview_i18n.EN_TEXT. Applied to preview_i18n at render time
# and followed by a generic CJK scrub for the remaining one-off strings.
EN_SUPPLEMENT: Dict[str, str] = {
    "源代码": "Source code",
    "保存更改": "Save changes",
    "设计稿": "Design draft",
    "交互原型": "Interactive prototype",
    "使用指南": "User guide",
    "打开预览": "Open preview",
    "自动保存": "Auto save",
    "设计": "Design",
    "开发": "Development",
    "测试": "Testing",
    "选择项目": "Select project",
    "项目说明\n在这里查看或编辑正文。": "Project notes\nReview or edit the content here.",
    "进度": "Progress",
    "已确认": "Confirmed",
    "审核中": "In review",
    "待更新": "Pending update",
    "播放": "Play",
    "暂停": "Pause",
    "禁用状态": "Disabled",
    "已完成": "Completed",
    "本周任务": "Weekly tasks",
    "标准": "Standard",
    "紧凑": "Compact",
    "宽松": "Comfortable",
    "关闭导航": "Close navigation",
    "今天": "Today",
    "标准按钮": "Standard button",
    "强调按钮": "Accent button",
    "透明按钮": "Transparent button",
    "胶囊标签": "Pill tag",
    "填充按钮": "Filled button",
    "描边按钮": "Outlined button",
    "文本按钮": "Text button",
    "圆角按钮": "Round button",
    "纸片组件": "Chip",
    "仅看已完成": "Completed only",
    "标准模式": "Standard mode",
    "选择或输入名称…": "Select or type a name…",
    "字体下拉框": "Font combo box",
    "多选下拉框": "Multi-selection combo box",
    "透明下拉框": "Transparent combo box",
    "树状下拉框": "Tree combo box",
    "多选树状下拉框": "Multi-selection tree combo box",
    "请输入单行文本…": "Enter single-line text…",
    "请输入密码": "Enter password",
    "输入标签后按回车": "Type a tag and press Enter",
    "标签输入框": "Token line edit",
    "代码编辑框": "Code editor",
    "高级日历选择器": "Pro calendar picker",
    "日历范围选择器": "Range calendar picker",
    "日期时间选择器": "Date time picker",
    "快捷键选择器": "Shortcut picker",
    "瀑布流布局": "Waterfall layout",
    "圆角列表组件": "Round list widget",
    "圆角列表视图": "Round list view",
    "分类卡片列表组件": "Category card list widget",
    "分类卡片列表视图": "Category card list view",
    "圆角表格组件": "Round table widget",
    "圆角表格视图": "Round table view",
    "下边框表格组件": "Line table widget",
    "下边框表格视图": "Line table view",
    "网状表格组件": "Grid table widget",
    "网状表格视图": "Grid table view",
    "分页组件": "Pager",
    "配置已成功应用，无需重启。": "Configuration applied without restart.",
    "当前为本地演示模式，修改仅保留在内存中。": "Local demo mode: changes stay in memory.",
    "吐司通知": "Toast notification",
    "进度吐司通知": "Progress toast",
    "收藏": "Favorite",
    "打印": "Print",
    "了解": "Got it",
    "曲名": "Title",
    "歌手": "Artist",
    "专辑": "Album",
    "年份": "Year",
    "时长": "Duration",
    "常规设置": "General settings",
    "软件更新": "Software update",
    "立即检查": "Check now",
    "软件版本": "Software version",
    "检查更新": "Check for updates",
    "显示密度": "Display density",
    "选择界面密度": "Choose interface density",
    "模糊半径": "Blur radius",
    "拖动滑块调整数值": "Drag slider to adjust",
    "强调色": "Accent color",
    "选择预设或自定义颜色": "Choose preset or custom color",
    "界面密度": "Interface density",
    "启用后台自动保存": "Enable background auto save",
    "启用后台定时保存": "Enable scheduled background save",
    "演示分组内多张卡片": "Multiple cards in a group",
    "多选下拉框设置卡": "Multi-selection combo setting card",
    "快捷键设置卡": "Shortcut setting card",
    "下拉调色盘设置卡": "Drop-down palette setting card",
    "自定义下拉调色盘设置卡": "Custom palette setting card",
    "下拉拾色器设置卡": "Drop-down picker setting card",
    "自定义下拉拾色器设置卡": "Custom picker setting card",
    "当前选项：Standard": "Current option: Standard",
    "主内容区域": "Main content area",
    "区块 #1": "Section #1",
    "区块 #2": "Section #2",
    "区块 #3": "Section #3",
    "区块 #4": "Section #4",
    "流式项 1": "Flow item 1",
    "流式项 2": "Flow item 2",
    "流式项 3": "Flow item 3",
    "流式项 4": "Flow item 4",
    "流式项 5": "Flow item 5",
    "流式项 6": "Flow item 6",
    "流式项 7": "Flow item 7",
    "流式项 8": "Flow item 8",
    "项目 1": "Item 1",
    "项目 2": "Item 2",
    "项目 3": "Item 3",
    "项目 4": "Item 4",
    "项目 5": "Item 5",
    "项目 6": "Item 6",
    "过渡页 A": "Transition page A",
    "面板项 A": "Panel item A",
    "面板项 B": "Panel item B",
    "启用重排动画（needAni=True）": "Enable reorder animation (needAni=True)",
    "可拖拽排序": "Drag to reorder",
    "允许滚动": "Allow scrolling",
    "启用阴影": "Enable shadow",
    "总是显示关闭": "Always show close",
    "水平值：30 · 垂直值：60": "Horizontal: 30 · Vertical: 60",
    "当前时间：14:30:00": "Current time: 14:30:00",
    "当前时间：09:15 AM": "Current time: 09:15 AM",
    "当前时间：12:30:00": "Current time: 12:30:00",
    "使用 TextDate 格式": "Use TextDate format",
    "显示秒列": "Show seconds column",
    "2026年": "2026",
    "12月": "December",
    "31日": "31",
    "当前状态：关闭": "Current state: off",
    "二态 CheckBox": "Two-state CheckBox",
    "三态 CheckBox（支持部分选中）": "Tri-state CheckBox (partial selection)",
    "带子标题的复选框": "CheckBox with subtitle",
    "子标题单选按钮": "Radio button with subtitle",
    "绑定 QAbstractItemModel 的数据驱动下拉选择框。": "Data-driven combo box bound to QAbstractItemModel.",
    "实现纯文本多行编辑控件。": "Plain-text multi-line editor.",
    "Fluent 纯文本多行编辑控件。": "Fluent plain-text multi-line editor.",
    "Fluent 只读富文本浏览器，支持 HTML 排版与链接点击。": "Fluent read-only rich-text browser with HTML layout and link clicks.",
    "带两个滑块的范围滑动条": "Range slider with two handles",
    "可点击跳转滑动条": "Clickable slider",
    "浮标提示滑动条": "Tooltip slider",
    "屏幕吸管": "Screen color picker",
    "颜色按钮": "Color button",
    "调色板": "Color palette",
    "下拉调色板": "Drop-down palette",
    "自定义下拉调色盘": "Custom drop-down palette",
    "自定义下拉拾色器": "Custom drop-down picker",
    "水平圆形拾色器": "Horizontal circle color picker",
    "垂直圆形拾色器": "Vertical circle color picker",
    "流式圆形拾色器": "Flow circle color picker",
    # ---- embedded data/workspace/conversation component copy ----
    "组合逻辑：": "Combine logic:",
    "满足全部 (AND)": "Match all (AND)",
    "满足任一 (OR)": "Match any (OR)",
    "添加条件": "Add condition",
    "清空": "Clear",
    "输入值…": "Enter value…",
    "删除条件": "Remove condition",
    "等于": "Equals",
    "不等于": "Not equals",
    "包含": "Contains",
    "开头为": "Starts with",
    "结尾为": "Ends with",
    "大于": "Greater than",
    "大于等于": "Greater than or equal",
    "小于": "Less than",
    "小于等于": "Less than or equal",
    "属于": "In",
    "为空": "Is empty",
    "不为空": "Is not empty",
    "是": "Yes",
    "否": "No",
    "未选择对象": "No object selected",
    "（多个值）": "(multiple values)",
    "任务中心": "Task Center",
    "全部": "All",
    "等待中": "Pending",
    "进行中": "Running",
    "已完成": "Completed",
    "失败": "Failed",
    "已取消": "Cancelled",
    "取消": "Cancel",
    "重试": "Retry",
    "清空已完成": "Clear finished",
    "暂无任务": "No tasks",
    "筛选日志关键词...": "Filter log keywords...",
    "复制": "Copy",
    "已读": "Read",
    "全部已读": "Mark all read",
    "暂无通知": "No notifications",
    "信息": "Info",
    "成功": "Success",
    "警告": "Warning",
    "错误": "Error",
    "固定": "Pin",
    "收起": "Collapse",
    "暂无打开的文档": "No open documents",
    "会话": "Conversations",
    "新建": "New",
    "筛选会话…": "Filter conversations…",
    "重命名": "Rename",
    "删除": "Delete",
    "未选择会话": "No conversation selected",
    "详情": "Details",
    "解除绑定": "Detach",
    "详情与审批": "Details & Approvals",
    "多会话 AI 工作区": "Multi-session AI Workspace",
    "空闲": "Idle",
    "生成中": "Streaming",
    "正在停止": "Stopping",
    "出错": "Error",
    "输入消息…": "Type a message…",
    "发送": "Send",
    "停止": "Stop",
    "工具调用": "Tool Calls",
    "审批": "Approvals",
    "场景引用": "Scene Citations",
    "附件": "Attachments",
    "暂无工具调用": "No tool calls",
    "暂无审批": "No approvals",
    "暂无场景引用": "No scene citations",
    "暂无附件": "No attachments",
    "当前为空状态：可配置标题、描述与操作回调。": "Empty state: configurable title, description and action callback.",
    "当前筛选条件下没有记录。": "No records match the current filter.",
    "可在内容、加载、空态、错误与离线状态间切换。": "Switch between content, loading, empty, error and offline states.",
    "StreamingChatView 离屏预览模式（WebEngine Markdown / KaTeX 流式渲染）。": "StreamingChatView offscreen preview (WebEngine Markdown / KaTeX streaming).",
    "StreamingChatView 使用 WebEngine 渲染 Markdown / KaTeX 流式消息。": "StreamingChatView renders Markdown / KaTeX streaming messages with WebEngine.",
    "StreamingChatView 预览区": "StreamingChatView preview area",
    "最近执行：保存 (Ctrl+S)": "Last executed: Save (Ctrl+S)",
    "当前运行于离屏环境，已跳过 Chromium 子进程自动挂载。": "Running offscreen: Chromium auto-mount skipped.",
    "WebEngine 环境就绪，可渲染 ECharts 交互图表。": "WebEngine ready: interactive ECharts chart available.",
    "按图标名搜索（如 HOME / EDIT / PLUS / ARROW）…": "Search icon names (e.g. HOME / EDIT / PLUS / ARROW)…",
    "上一页": "Previous",
    "下一页": "Next",
    "图标总数": "Total icons",
    "按钮状态：已就绪": "Button state: ready",
    "工具按钮状态：已就绪": "Tool button state: ready",
    "当前选中：Star Platinum": "Selected: Star Platinum",
    "当前引用条目：#1": "Active citation: #1",
    "安装 ToolTipFilter 的按钮": "Button with ToolTipFilter",
    "安装 ToolTipFilter 的标签（500ms）": "Label with ToolTipFilter (500ms)",
    "自动滚动": "Auto scroll",
    "工具/任务": "Tools / Tasks",
    "引用": "Citations",
    "用户": "User",
    "助手": "Assistant",
    "工具": "Tool",
    "生成中…": "Generating…",
    "回到底部": "Back to bottom",
    "已停止": "Stopped",
    "待审批": "Pending approval",
    "已批准": "Approved",
    "已拒绝": "Rejected",
    "已过期": "Expired",
    "已失效": "Superseded",
    "拒绝": "Reject",
    "确认应用": "Apply",
    "差异预览": "Diff preview",
    "编辑草稿": "Edit draft",
    "查看原文": "View original",
    "复制原文": "Copy original",
    "复制引用": "Copy citation",
    "定位": "Locate",
    "已定位": "Located",
    "已删除": "Deleted",
    "不确定": "Unknown",
    "运行中": "Running",
    "开": "On",
    "关": "Off",
    "复制原始消息": "Copy raw message",
    "重试消息": "Retry message",
    "已停止生成，保留已接收内容。": "Generation stopped; received content is kept.",
    "尝试": "attempts",
}


def _S(lang: str, zh: str, en: str) -> str:
    return zh if lang == "zh" else en


def _has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", str(text or "")))


def _load_js_data(path: Path, var_name: str) -> Dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    m = re.search(rf"window\.{var_name}\s*=\s*(\{{[\s\S]*\}})\s*;\s*$", raw)
    if not m:
        raise RuntimeError(f"Unexpected JS data format in {path}")
    return json.loads(m.group(1))


def _load_manifest() -> Dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _widget_meta() -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Return ``{lang: {widget_id: {page, group, widget}}}`` from data-ia."""
    out: Dict[str, Dict[str, Dict[str, Any]]] = {"zh": {}, "en": {}}
    for lang, path, var in (
        ("zh", SITE_DIR / "data-ia.js", "DOCS_IA"),
        ("en", SITE_DIR / "data-ia.en.js", "DOCS_IA_EN"),
    ):
        data = _load_js_data(path, var)
        for page in data.get("pages", []):
            for group in page.get("widgetGroups", []):
                for widget in group.get("widgets", []):
                    out[lang][str(widget["id"])] = {
                        "page": page,
                        "group": group,
                        "widget": widget,
                    }
    return out


# ---------------------------------------------------------------------------
# Qt environment helpers
# ---------------------------------------------------------------------------

def _ensure_native_platform() -> None:
    if sys.platform != "win32":
        return
    plat = os.environ.get("QT_QPA_PLATFORM", "").strip().lower()
    if plat == "offscreen":
        os.environ["QT_QPA_PLATFORM"] = "windows"


def _init_qt():
    _ensure_native_platform()
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    families: List[str] = []
    for fname in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "segoeuib.ttf", "consola.ttf"):
        fpath = win_fonts / fname
        if fpath.exists():
            fid = QFontDatabase.addApplicationFont(str(fpath))
            if fid >= 0:
                families.extend(QFontDatabase.applicationFontFamilies(fid))
    preferred = "Microsoft YaHei UI"
    if preferred not in families:
        preferred = next((f for f in families if "YaHei" in f), families[0] if families else "Segoe UI")
    app.setFont(QFont(preferred, 10))
    return app


def _apply_theme() -> None:
    from fluentkit import DensityMode, Theme, resetDesignTokens, setDensity, setReducedMotion, setTheme, setThemeColor

    resetDesignTokens()
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    setDensity(DensityMode.STANDARD)
    setReducedMotion(False)


def _flush(ms: int = 80) -> None:
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()


def _cleanup_widget(widget) -> None:
    if widget is None:
        return
    for name in ("cleanup", "shutdown", "stop"):
        fn = getattr(widget, name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    try:
        from PySide6.QtCore import QThread

        for th in widget.findChildren(QThread):
            try:
                if th.isRunning():
                    th.blockSignals(True)
                    th.requestInterruption()
                    if not th.wait(3000):
                        th.terminate()
                        th.wait(1000)
            except Exception:
                pass
    except Exception:
        pass
    try:
        widget.close()
    except Exception:
        pass
    try:
        widget.deleteLater()
    except Exception:
        pass
    _flush(30)


# ---------------------------------------------------------------------------
# Resolution: dedicated previews, curated Gallery previews, direct classes
# ---------------------------------------------------------------------------

def _build_nav_index() -> Dict[str, Dict[str, Any]]:
    from examples.liber_gallery import gallery_navigation as gn

    index: Dict[str, Dict[str, Any]] = {}
    for item in gn.ITEMS:
        item_id = str(item.get("itemId") or "")
        for key in (item_id, str(item.get("displayName") or ""), str(item.get("title") or "")):
            if key and key not in index:
                index[key] = item
        for alias in item.get("aliases") or []:
            if alias and alias not in index:
                index[str(alias)] = item
    return index


_CURATED_ID_OVERRIDES = {
    "StreamingChatView": "chat-streaming-web",
    "EChartsWidget": "echarts-chart",
    "EChartsWidgetStrict": "echarts-chart",
    "ChartManager": "echarts-chart",
}


def _match_curated(widget: Dict[str, Any], nav_index: Dict[str, Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Return ``(item, exact)`` where exact means the key is the item's own id/name."""
    override_target = _CURATED_ID_OVERRIDES.get(str(widget["id"]))
    if override_target:
        item = nav_index.get(override_target)
        if item is not None:
            return item, True
    for key in (str(widget["id"]), str(widget.get("nameEn") or ""), str(widget.get("name") or "")):
        item = nav_index.get(key)
        if item is not None:
            own_keys = {
                str(item.get("itemId") or ""),
                str(item.get("displayName") or ""),
                str(item.get("title") or ""),
            }
            return item, key in own_keys
    return None, False


def _dedicated_shot_factory(widget_id: str):
    try:
        from examples.liber_gallery.widget_shot_previews import get_preview_factory

        return get_preview_factory(widget_id)
    except Exception:
        return None


def _create_curated_preview(item: Dict[str, Any]):
    if item.get("targetKey"):
        origin = str(item.get("origin") or "custom")
        if origin == "official":
            from examples.liber_gallery.official_targets import create_target
        else:
            from examples.liber_gallery.custom_targets import create_target
        return create_target(item)
    from examples.liber_gallery.previews import create_preview_widget

    return create_preview_widget(str(item.get("previewFactory") or ""))


def _is_fallback_preview(widget) -> bool:
    if widget is None:
        return True
    try:
        if widget.objectName() == "GalleryDependencyFallback":
            return True
    except Exception:
        pass
    try:
        from PySide6.QtWidgets import QWidget

        for obj in widget.findChildren(QWidget):
            if obj.objectName() == "GalleryDependencyFallback":
                return True
    except Exception:
        pass
    return False


_SKIP_CLASS_RE = re.compile(
    r"(Window|Dialog|Menu|Player|Video|Volume|Web|Scene|Vispy|Drawing|Acrylic|Flyout|"
    r"ToolTip|Splash|Drawer|TitleBar|SystemTray|Translator|QConfig|Delegate|Style$|"
    r"Layout$|Binder|Model|Controller|Repository|Coordinator|Replayer|Guard|Token|Lock|"
    r"Cache|Parser|Enum|Level$|Position$|Mode$|Decision|Snapshot|Store|Stack|Utils|"
    r"Workflow|History|Host|Workspace|Center|Console|Notification|Attachment|Citation|"
    r"Selector$|Wizard|Dock|Screen|Charts|CommandManager|CommandPalette|FilterBuilder|"
    r"Inspector|FluentWidget$|MaskDialogBase$)"
)


def _import_path_symbols(meta: Optional[Dict[str, Any]]) -> Tuple[str, List[str]]:
    if not meta:
        return "", []
    api = meta.get("widget", {}).get("api") or {}
    imp = str(api.get("importPath") or "")
    m = re.match(r"\s*from\s+([\w\.]+)\s+import\s+(.+)$", imp, re.S)
    if not m:
        return "", []
    names = []
    for part in m.group(2).replace("\n", " ").split(","):
        name = part.strip().split(" as ")[0].strip()
        if name:
            names.append(name)
    return m.group(1), names


_REPRESENTATIVE_ONLY_CLASSES = {
    "CardWidget",
    "ElevatedCardWidget",
    "HeaderCardWidget",
    "CardSeparator",
    "NavigationBar",
    "NavigationSeparator",
    "NavigationWidget",
    "NavigationDisplayMode",
    "BreadcrumbWidget",
    "BreadcrumbItem",
    "PipsPager",
    "FlipView",
    "VerticalFlipView",
    "HorizontalFlipView",
    "DatePickerBase",
    "TimePickerBase",
    "MediaPlayBarBase",
    "MediaPlayBarButton",
    "DocumentTabView",
    "SuggestionCard",
    "SuggestionCardGroup",
    "VirtualMessageList",
    "VirtualMessageRowWidget",
    "FrozenColumnTableView",
    "ExtendedToolCallCard",
    "EditableApprovalCard",
    "PixmapLabel",
}


def _resolve_widget_class(widget: Dict[str, Any], meta: Optional[Dict[str, Any]]):
    """Resolve an importable fluentkit QWidget subclass matching this manifest entry."""
    from PySide6.QtWidgets import QWidget

    requested = []
    for key in (widget["id"], widget.get("nameEn"), widget.get("name")):
        key = str(key or "")
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) and key not in requested:
            requested.append(key)
    module_name, symbols = _import_path_symbols(meta)
    module = None
    if module_name:
        try:
            module = importlib.import_module(module_name)
        except Exception:
            module = None

    import fluentkit as fk

    for name in requested:
        candidates = []
        if hasattr(fk, name):
            candidates.append(getattr(fk, name))
        if module is not None and name in symbols and hasattr(module, name):
            candidates.append(getattr(module, name))
        for obj in candidates:
            if not isinstance(obj, type):
                continue
            if not issubclass(obj, QWidget):
                continue
            if _SKIP_CLASS_RE.search(obj.__name__) or _SKIP_CLASS_RE.search(name):
                continue
            if obj.__name__ in _REPRESENTATIVE_ONLY_CLASSES or name in _REPRESENTATIVE_ONLY_CLASSES:
                continue
            return obj
    return None


def _orientation():
    from PySide6.QtCore import Qt

    return Qt.Orientation.Horizontal


def _qcolor(value: str):
    from PySide6.QtGui import QColor

    return QColor(value)


def _home_icon():
    from fluentkit import FluentIcon

    return FluentIcon.HOME


_PARAM_DEFAULTS: Dict[str, Callable[[str], Any]] = {
    "parent": lambda lang: None,
    "orient": lambda lang: _orientation(),
    "orientation": lambda lang: _orientation(),
    "color": lambda lang: _qcolor("#009faa"),
    "title": lambda lang: _S(lang, "示例标题", "Sample title"),
    "text": lambda lang: _S(lang, "示例文本", "Sample text"),
    "name": lambda lang: "User",
    "icon": lambda lang: _home_icon(),
    "isSelectable": lambda lang: True,
    "routeKey": lambda lang: "home",
    "index": lambda lang: 0,
    "content": lambda lang: _S(lang, "示例内容", "Sample content"),
    "item_or_title": lambda lang: _S(lang, "示例建议", "Sample suggestion"),
}


def _instantiate_widget(cls, lang: str):
    try:
        sig = inspect.signature(cls.__init__)
    except Exception:
        sig = None
    args: List[Any] = []
    kwargs: Dict[str, Any] = {}
    if sig is not None:
        for param in sig.parameters.values():
            if param.name == "self":
                continue
            if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            if param.default is not inspect._empty:
                continue
            builder = _PARAM_DEFAULTS.get(param.name)
            if builder is None:
                return None
            if param.kind == param.POSITIONAL_ONLY:
                args.append(builder(lang))
            else:
                kwargs[param.name] = builder(lang)
    return cls(*args, **kwargs)


def _configure_sample_widget(widget, cls_name: str, lang: str) -> None:
    """Give a directly instantiated control representative sample content."""
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractItemView,
        QAbstractSlider,
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QLineEdit,
        QListView,
        QListWidget,
        QPlainTextEdit,
        QProgressBar,
        QRadioButton,
        QScrollBar,
        QSpinBox,
        QTabWidget,
        QTableView,
        QTableWidget,
        QTableWidgetItem,
        QTextEdit,
        QToolButton,
        QTreeView,
        QTreeWidget,
        QTreeWidgetItem,
    )

    from fluentkit import FluentIcon

    sample_action = _S(lang, "示例操作", "Sample action")
    sample_tooltip = _S(lang, "示例提示", "Sample tooltip")

    try:
        if isinstance(widget, QToolButton):
            widget.setIcon(FluentIcon.SETTING)
            widget.setIconSize(QSize(24, 24))
            widget.setToolTip(sample_tooltip)
        elif isinstance(widget, QAbstractButton):
            if cls_name in ("CheckBox", "RadioButton", "SubtitleCheckBox", "SubtitleRadioButton"):
                widget.setText(_S(lang, "启用自动保存", "Enable auto save"))
            else:
                widget.setText(sample_action)
            if isinstance(widget, (QCheckBox, QRadioButton)):
                widget.setChecked(True)
            if cls_name.startswith(("Toggle", "TransparentToggle")):
                try:
                    widget.setCheckable(True)
                    widget.setChecked(True)
                except Exception:
                    pass
        elif isinstance(widget, QDoubleSpinBox):
            widget.setRange(-10.0, 10.0)
            widget.setDecimals(2)
            widget.setValue(3.14)
        elif isinstance(widget, QSpinBox):
            widget.setRange(0, 100)
            widget.setValue(42)
        elif isinstance(widget, QComboBox):
            widget.addItems([_S(lang, "标准模式", "Standard"), _S(lang, "紧凑模式", "Compact"), _S(lang, "宽松模式", "Comfortable")])
            widget.setCurrentIndex(1)
        elif isinstance(widget, QLineEdit):
            widget.setPlaceholderText(_S(lang, "请输入内容…", "Enter text…"))
            widget.setText(_S(lang, "示例输入", "Sample input"))
        elif isinstance(widget, (QTextEdit, QPlainTextEdit)):
            widget.setPlainText(_S(lang, "示例正文内容\n支持多行编辑与主题适配。", "Sample content\nSupports multi-line editing and theme adaptation."))
        elif isinstance(widget, QScrollBar):
            widget.setRange(0, 100)
            widget.setValue(40)
            widget.setFixedSize(240, 18)
        elif isinstance(widget, QAbstractSlider):
            widget.setRange(0, 100)
            widget.setValue(60)
        elif isinstance(widget, QProgressBar):
            widget.setRange(0, 100)
            widget.setValue(64)
        elif isinstance(widget, QTabWidget):
            from PySide6.QtWidgets import QVBoxLayout

            from fluentkit import BodyLabel, SimpleCardWidget

            for idx in range(1, 4):
                page = SimpleCardWidget(widget)
                pl = QVBoxLayout(page)
                pl.setContentsMargins(14, 12, 14, 12)
                pl.addWidget(BodyLabel(_S(lang, f"选项卡内容 {idx}", f"Tab content {idx}"), page))
                widget.addTab(page, _S(lang, f"标签 {idx}", f"Tab {idx}"))
            widget.setCurrentIndex(1)
        elif isinstance(widget, QListWidget):
            widget.addItems([_S(lang, f"列表项 {i}", f"List item {i}") for i in range(1, 7)])
        elif isinstance(widget, QTreeWidget):
            widget.setHeaderLabels([_S(lang, "名称", "Name"), _S(lang, "状态", "Status")])
            for i in range(1, 5):
                top = QTreeWidgetItem([_S(lang, f"节点 {i}", f"Node {i}"), _S(lang, "常规", "Normal")])
                top.addChild(QTreeWidgetItem([_S(lang, "子项", "Child"), _S(lang, "就绪", "Ready")]))
                widget.addTopLevelItem(top)
            widget.expandAll()
        elif isinstance(widget, QTableWidget):
            widget.setRowCount(4)
            widget.setColumnCount(3)
            widget.setHorizontalHeaderLabels([_S(lang, "名称", "Name"), _S(lang, "大小", "Size"), _S(lang, "状态", "Status")])
            for r in range(4):
                for c, val in enumerate(
                    (_S(lang, f"文件 {r + 1}.dat", f"file_{r + 1}.dat"), f"{12 + r * 7} KB", _S(lang, "就绪", "Ready"))
                ):
                    widget.setItem(r, c, QTableWidgetItem(val))
        elif isinstance(widget, QTableView):
            from PySide6.QtGui import QStandardItem, QStandardItemModel

            model = QStandardItemModel(4, 3, widget)
            model.setHorizontalHeaderLabels([_S(lang, "名称", "Name"), _S(lang, "大小", "Size"), _S(lang, "状态", "Status")])
            for r in range(4):
                for c, val in enumerate(
                    (_S(lang, f"文件 {r + 1}.dat", f"file_{r + 1}.dat"), f"{12 + r * 7} KB", _S(lang, "就绪", "Ready"))
                ):
                    model.setItem(r, c, QStandardItem(val))
            widget.setModel(model)
            if hasattr(widget, "setSortingEnabled"):
                widget.setSortingEnabled(True)
        elif isinstance(widget, QListView):
            from PySide6.QtGui import QStandardItem, QStandardItemModel

            model = QStandardItemModel(widget)
            for i in range(1, 7):
                model.appendRow(QStandardItem(_S(lang, f"列表项 {i}", f"List item {i}")))
            widget.setModel(model)
        elif isinstance(widget, QTreeView):
            from PySide6.QtGui import QStandardItem, QStandardItemModel

            model = QStandardItemModel(widget)
            model.setHorizontalHeaderLabels([_S(lang, "名称", "Name"), _S(lang, "状态", "Status")])
            for i in range(1, 5):
                top = [QStandardItem(_S(lang, f"节点 {i}", f"Node {i}")), QStandardItem(_S(lang, "常规", "Normal"))]
                top[0].appendRow([QStandardItem(_S(lang, "子项", "Child")), QStandardItem(_S(lang, "就绪", "Ready"))])
                model.appendRow(top)
            widget.setModel(model)
            if hasattr(widget, "expandAll"):
                widget.expandAll()
        elif isinstance(widget, QAbstractItemView):
            pass
        elif hasattr(widget, "setText") and callable(getattr(widget, "text", None)):
            widget.setText(f"{cls_name} {_S(lang, '示例', 'sample')}")
    except Exception:
        pass

    if cls_name == "TopNavigationBar":
        try:
            from fluentkit import FluentIcon

            widget.addItem("home", FluentIcon.HOME, _S(lang, "概览", "Overview"))
            widget.addItem("data", FluentIcon.FOLDER, _S(lang, "数据", "Data"))
            widget.addItem("settings", FluentIcon.SETTING, _S(lang, "设置", "Settings"))
            widget.setCurrentItem("home")
        except Exception:
            pass


def _is_large_control(widget) -> bool:
    from PySide6.QtWidgets import QAbstractItemView, QTabWidget

    return isinstance(widget, (QAbstractItemView, QTabWidget))


def _build_class_body(cls, cls_name: str, lang: str):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout

    from fluentkit import CardWidget, CaptionLabel

    widget = None
    try:
        widget = _instantiate_widget(cls, lang)
    except Exception:
        widget = None
    if widget is None:
        return None
    _configure_sample_widget(widget, cls_name, lang)
    body = CardWidget()
    body.setObjectName("WidgetShotBody")
    lay = QVBoxLayout(body)
    lay.setContentsMargins(22, 18, 22, 18)
    lay.setSpacing(10)
    caption = CaptionLabel(f"{cls_name} · {_S(lang, '交互预览', 'interactive preview')}", body)
    if _is_large_control(widget):
        widget.setMinimumHeight(260)
        widget.setMinimumWidth(760)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        lay.addWidget(widget, 1)
        lay.addWidget(caption, 0, Qt.AlignmentFlag.AlignLeft)
    else:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)
        row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        row.addWidget(caption, 0, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(0)
    return body


# ---------------------------------------------------------------------------
# English localization scrub
# ---------------------------------------------------------------------------

def _install_en_supplement() -> None:
    from examples.liber_gallery import preview_i18n

    for zh, en in EN_SUPPLEMENT.items():
        preview_i18n.EN_TEXT.setdefault(zh, en)


def _english_fallback(text: str, role: str, widget_name: str, index: int = 0) -> str:
    cleaned = str(text or "").strip()
    # Keep any meaningful ASCII fragment before discarding CJK.
    ascii_part = re.sub(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+", " ", cleaned)
    ascii_part = re.sub(r"\s+", " ", ascii_part).strip(" :：-·,，、./")
    if ascii_part and re.search(r"[A-Za-z0-9]", ascii_part) and len(ascii_part) >= 2:
        return ascii_part
    if role == "title":
        return widget_name
    if role == "desc":
        return f"Interactive preview of {widget_name}."
    if role == "option":
        return f"Option {index + 1}"
    if role == "item":
        return f"Item {index + 1}"
    if role == "cell":
        return f"Cell {index + 1}"
    if role == "placeholder":
        return "Enter value"
    if role == "multiline":
        return "Sample content"
    if role == "action":
        return "Action"
    if role == "menu":
        return "Menu"
    return "Sample"


def _scrub_cjk_tree_en(root, widget_name: str) -> None:
    """Replace any remaining CJK text in the widget tree with English copy."""
    from PySide6.QtCore import QObject
    from PySide6.QtGui import QAction
    from PySide6.QtCore import QModelIndex, Qt
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractItemView,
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
        QTreeWidgetItem,
        QWidget,
    )

    from examples.liber_gallery.preview_i18n import translate_text_en

    def clean(text: str, role: str, index: int = 0) -> str:
        if not isinstance(text, str) or not text:
            return text
        translated = translate_text_en(text)
        if not _has_cjk(translated):
            return translated
        return _english_fallback(translated, role, widget_name, index)

    def set_silent(obj, setter, value: str) -> None:
        prev = None
        try:
            if hasattr(obj, "blockSignals"):
                prev = obj.blockSignals(True)
            setter(value)
        except Exception:
            pass
        finally:
            if hasattr(obj, "blockSignals") and prev is not None:
                try:
                    obj.blockSignals(prev)
                except Exception:
                    pass

    widgets = [root] + list(root.findChildren(QWidget))
    objects = [root] + list(root.findChildren(QObject))
    for _ in range(2):
        for obj in objects:
            try:
                if isinstance(obj, QAction):
                    if _has_cjk(obj.text()):
                        set_silent(obj, obj.setText, clean(obj.text(), "action"))
                    if _has_cjk(obj.toolTip()):
                        set_silent(obj, obj.setToolTip, clean(obj.toolTip(), "action"))
                    if _has_cjk(obj.statusTip()):
                        set_silent(obj, obj.setStatusTip, clean(obj.statusTip(), "action"))
                if isinstance(obj, QMenu) and _has_cjk(obj.title()):
                    set_silent(obj, obj.setTitle, clean(obj.title(), "menu"))
            except Exception:
                continue
        for w in widgets:
            try:
                if isinstance(w, QWidget) and _has_cjk(w.toolTip()):
                    w.setToolTip(clean(w.toolTip(), "action"))
                if isinstance(w, QLabel):
                    txt = w.text()
                    if _has_cjk(txt):
                        role = "desc" if len(txt) > 20 else "title"
                        w.setText(clean(txt, role))
                elif isinstance(w, QAbstractButton):
                    txt = w.text()
                    if _has_cjk(txt):
                        w.setText(clean(txt, "action"))
                elif isinstance(w, QLineEdit):
                    placeholder = w.placeholderText()
                    if _has_cjk(placeholder):
                        w.setPlaceholderText(clean(placeholder, "placeholder"))
                    if _has_cjk(w.text()):
                        w.setText(clean(w.text(), "placeholder"))
                elif isinstance(w, QComboBox):
                    for i in range(w.count()):
                        old = w.itemText(i)
                        if _has_cjk(old):
                            prev = w.blockSignals(True)
                            try:
                                w.setItemText(i, clean(old, "option", i))
                            finally:
                                w.blockSignals(prev)
                    if _has_cjk(w.placeholderText()):
                        w.setPlaceholderText(clean(w.placeholderText(), "placeholder"))
                elif isinstance(w, QTabBar):
                    for i in range(w.count()):
                        if _has_cjk(w.tabText(i)):
                            w.setTabText(i, clean(w.tabText(i), "option", i))
                elif isinstance(w, QTableWidget):
                    for c in range(w.columnCount()):
                        it = w.horizontalHeaderItem(c)
                        if it is not None and _has_cjk(it.text()):
                            set_silent(it, it.setText, clean(it.text(), "option", c))
                    for r in range(w.rowCount()):
                        for c in range(w.columnCount()):
                            it = w.item(r, c)
                            if it is not None and _has_cjk(it.text()):
                                set_silent(it, it.setText, clean(it.text(), "cell", r * w.columnCount() + c))
                elif isinstance(w, QListWidget):
                    for i in range(w.count()):
                        it = w.item(i)
                        if it is not None and _has_cjk(it.text()):
                            set_silent(it, it.setText, clean(it.text(), "item", i))
                elif isinstance(w, QTreeWidget):
                    try:
                        header = w.headerItem() if hasattr(w, "headerItem") else None
                        if header is not None:
                            for c in range(header.columnCount()):
                                if _has_cjk(header.text(c)):
                                    header.setText(c, clean(header.text(c), "title"))
                    except Exception:
                        pass

                    def walk_item(item: QTreeWidgetItem) -> None:
                        if item is None:
                            return
                        for c in range(item.columnCount()):
                            if _has_cjk(item.text(c)):
                                item.setText(c, clean(item.text(c), "item", c))
                        for i in range(item.childCount()):
                            walk_item(item.child(i))

                    for i in range(w.topLevelItemCount()):
                        walk_item(w.topLevelItem(i))
                elif isinstance(w, QAbstractItemView):
                    model = w.model() if hasattr(w, "model") else None
                    if model is not None:
                        try:
                            for c in range(model.columnCount()):
                                hd = model.headerData(c, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
                                if isinstance(hd, str) and _has_cjk(hd):
                                    model.setHeaderData(c, Qt.Orientation.Horizontal, clean(hd, "option", c), Qt.ItemDataRole.DisplayRole)

                            def walk_model(parent_index: QModelIndex) -> None:
                                rows = model.rowCount(parent_index)
                                cols = model.columnCount(parent_index)
                                for r in range(rows):
                                    for c in range(cols):
                                        idx = model.index(r, c, parent_index)
                                        val = model.data(idx, Qt.ItemDataRole.DisplayRole)
                                        if isinstance(val, str) and _has_cjk(val):
                                            model.setData(idx, clean(val, "cell", r * max(1, cols) + c), Qt.ItemDataRole.DisplayRole)
                                    child_index = model.index(r, 0, parent_index)
                                    if model.hasChildren(child_index):
                                        walk_model(child_index)

                            walk_model(QModelIndex())
                        except Exception:
                            pass
                elif isinstance(w, (QPlainTextEdit, QTextEdit)):
                    if _has_cjk(w.placeholderText()):
                        w.setPlaceholderText(clean(w.placeholderText(), "placeholder"))
                    body = w.toPlainText()
                    if _has_cjk(body):
                        cleaned_lines = [line if not _has_cjk(line) else clean(line, "desc") for line in body.splitlines()]
                        text = "\n".join(cleaned_lines)
                        if _has_cjk(text):
                            text = _english_fallback(body, "multiline", widget_name)
                        w.setPlainText(text)
                elif hasattr(w, "text") and callable(getattr(w, "text", None)) and hasattr(w, "setText"):
                    txt = w.text()
                    if isinstance(txt, str) and _has_cjk(txt):
                        set_silent(w, w.setText, clean(txt, "title"))
            except Exception:
                continue


# ---------------------------------------------------------------------------
# Host shell, capture, report
# ---------------------------------------------------------------------------

def _build_host(widget_rec: Dict[str, Any], body, lang: str, *,
                name: str, origin: str, category: str, group: str, wide: bool):
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

    from fluentkit import (
        CaptionLabel,
        HorizontalSeparator,
        SimpleCardWidget,
        StrongBodyLabel,
        Tag,
        TagVariant,
    )

    root = SimpleCardWidget()
    root.setObjectName("WidgetShotRoot")
    lay = QVBoxLayout(root)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(10)

    head = QHBoxLayout()
    head.setContentsMargins(0, 0, 0, 0)
    title = StrongBodyLabel(name, root)
    title.setStyleSheet("font-size: 15px; font-weight: 600; background: transparent;")
    head.addWidget(title)
    head.addStretch(1)
    origin_label = _S(lang, ORIGIN_LABEL.get(origin, ("二开", "Custom"))[0], ORIGIN_LABEL.get(origin, ("二开", "Custom"))[1])
    variant_map = {
        "official": TagVariant.INFO,
        "pro": TagVariant.ACCENT,
        "enhanced": TagVariant.WARNING,
        "custom": TagVariant.SUCCESS,
    }
    head.addWidget(Tag(origin_label, variant=variant_map.get(origin, TagVariant.NEUTRAL), parent=root))
    lay.addLayout(head)

    meta_text = " · ".join(part for part in (str(widget_rec["id"]), category, group) if part)
    lay.addWidget(CaptionLabel(meta_text, root))
    lay.addWidget(HorizontalSeparator(root))
    lay.addWidget(body, 1)
    root.setFixedWidth(WIDTH_WIDE if wide else WIDTH_STANDARD)
    return root


def _prepare_echarts_preset(body, lang: str) -> Dict[str, Any]:
    """Mount and verify a dedicated EChartsWidget + preset preview."""
    from scripts import shots_liber

    evidence: Dict[str, Any] = {}
    mount = getattr(body, "_mount_real", None)
    if not callable(mount):
        raise RuntimeError("chart preset preview has no _mount_real")
    mount()
    state = getattr(body, "_mounted_state", {}) or {}
    chart = state.get("chart")
    if chart is None:
        info = getattr(body, "_info_label", None)
        raise RuntimeError(f"EChartsWidget failed to mount: {info.text() if info is not None else 'chart is None'}")
    ok = shots_liber._wait_until(lambda: bool(getattr(chart, "isLoaded", False)), timeout_ms=15000)
    if not ok:
        raise RuntimeError("EChartsWidget did not finish loading within 15s")
    shots_liber._flush(300)
    applied = shots_liber._wait_until(
        lambda: bool(shots_liber._wait_js(chart, "window.__shotChartApplied === true || !!window.__shotChartError", timeout_ms=800)),
        timeout_ms=10000,
    )
    if not applied:
        raise RuntimeError("EChartsWidget did not apply its preset option")
    chart_error = shots_liber._wait_js(chart, "window.__shotChartError || ''", timeout_ms=3000)
    if chart_error:
        raise RuntimeError(f"ECharts option failed: {str(chart_error)[:300]}")
    console_errors = shots_liber._wait_js(chart, "JSON.stringify(window.__shotConsoleErrors || [])", timeout_ms=3000)
    if console_errors and console_errors not in ("[]", ""):
        raise RuntimeError(f"ECharts console errors: {str(console_errors)[:300]}")
    shots_liber._flush(1100)
    canvas_js = "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 100)"
    has_canvas = shots_liber._wait_js(chart, canvas_js, timeout_ms=12000)
    if not has_canvas:
        shots_liber._flush(900)
        has_canvas = shots_liber._wait_js(chart, canvas_js, timeout_ms=8000)
    if not has_canvas:
        raise RuntimeError("EChartsWidget canvas did not initialize")
    cfg = None
    try:
        cfg = body._chart_manager.get_chart_config("gallery_demo")
    except Exception:
        pass
    if isinstance(cfg, dict):
        blob = json.dumps(cfg, ensure_ascii=False)
        if lang == "en" and re.search(r"[\u4e00-\u9fff]", blob):
            raise RuntimeError(f"ECharts option still contains Chinese: {blob[:200]}")
        evidence["chartTitle"] = str((cfg.get("title") or {}).get("text", ""))
    evidence["backend"] = "windows QtWebEngine Chromium"
    evidence["webCanvasReady"] = True
    shots_liber._flush(600)
    return evidence


def _prepare_vispy_preview(body, lang: str, wid: str) -> Dict[str, Any]:
    """Fit and verify a dedicated VispySceneView / read_asset preview."""
    from scripts import shots_liber

    evidence: Dict[str, Any] = {}
    scene = getattr(body, "sceneView", None)
    if scene is None:
        raise RuntimeError(f"{wid}: preview has no sceneView")
    shots_liber._flush(320)
    if getattr(scene, "is_degraded", False):
        raise RuntimeError(f"{wid}: VispySceneView is in degraded mode")
    shots_liber._sanitize_scene_sources(scene)
    layer_ids = list(getattr(body, "assetLayerIds", []) or [])
    if not layer_ids:
        single = getattr(body, "assetLayerId", "")
        if single:
            layer_ids = [single]
    if len(layer_ids) == 1:
        scene.fit_layer(layer_ids[0])
    elif hasattr(scene, "fit_visible"):
        scene.fit_visible()
    elif layer_ids:
        scene.fit_layer(layer_ids[0])
    cam = getattr(body, "_preferred_camera", None)
    if cam:
        scene.set_camera_state(elevation=float(cam[0]), azimuth=float(cam[1]))
    shots_liber._flush(420)
    canvas = shots_liber._get_gl_canvas(scene)
    gl_colors = -1
    if canvas is not None:
        gl_colors = shots_liber._gl_canvas_nonblank(canvas, wid, min_colors=4)
    evidence.update(
        backend=f"windows native OpenGL (vispy {__import__('vispy').__version__})",
        layers=len(scene.layers()) if hasattr(scene, "layers") else len(layer_ids),
        glUniqueColors=gl_colors,
        renderBackend=str(getattr(scene, "render_backend", "")),
    )
    return evidence


def _prepare_special_body(widget_rec: Dict[str, Any], item: Optional[Dict[str, Any]], body, lang: str) -> Dict[str, Any]:
    """Run native-GL/QtWebEngine preparation used by existing Liber shots."""
    evidence: Dict[str, Any] = {}
    wid = str(widget_rec["id"])
    fkey = str((item or {}).get("previewFactory") or "")
    prepare_key = str(getattr(body, "_shot_prepare_key", "") or "")
    try:
        from scripts import shots_liber

        if prepare_key == "echarts_preset":
            evidence = _prepare_echarts_preset(body, lang)
        elif prepare_key in ("vispy_scene", "vispy_asset", "vispy_colorbar"):
            evidence = _prepare_vispy_preview(body, lang, wid)
        elif wid == "scene-viewer-page":
            with shots_liber._viewcube_patch_cm()(lang == "en"):
                evidence = shots_liber._prepare_and_verify("scene_viewer_page", body, lang)
        elif fkey in ("echarts_chart", "chat_streaming_web"):
            evidence = shots_liber._prepare_and_verify(fkey, body, lang)
        elif wid in ("ScenePropertyPanel", "ScenePropertyBinder") and hasattr(body, "sceneView"):
            scene = getattr(body, "sceneView", None)
            panel = getattr(body, "propertyPanel", None)
            if scene is not None:
                shots_liber._flush(250)
                shots_liber._sanitize_scene_sources(scene, panel)
                scene.set_camera_state(center=(0.0, 0.0, 0.2), distance=7.8, elevation=28.0, azimuth=45.0)
                shots_liber._flush(250)
    except Exception as exc:
        evidence["prepareError"] = f"{type(exc).__name__}: {exc}"
    return evidence


def _save_png(root, out_path: Path) -> Tuple[int, int, int, str]:
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap

    out_path.parent.mkdir(parents=True, exist_ok=True)
    _flush(100)
    pm: QPixmap = root.grab()
    if pm.isNull():
        raise RuntimeError(f"Null pixmap for {out_path}")
    dpr = float(pm.width()) / max(1.0, float(root.width()))
    if abs(dpr - 1.0) > 0.01:
        pm = pm.scaled(root.width(), root.height(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    tmp = out_path.with_suffix(".tmp.png")
    if not pm.save(str(tmp), "PNG"):
        raise RuntimeError(f"Failed to save temporary PNG for {out_path}")
    try:
        with Image.open(tmp) as raw:
            rgba = raw.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, SURFACE_BG)
            canvas.paste(rgba, mask=rgba.split()[3])
            canvas.save(out_path, "PNG", optimize=True)
            width, height = canvas.size
            small = canvas.resize((64, 64))
            colors = small.getcolors(maxcolors=4096) or []
            if len(colors) < 4:
                raise RuntimeError(f"Suspiciously flat screenshot for {out_path}: {len(colors)} colors")
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    data = out_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    return width, height, len(data), digest


def _collect_shot_audit_texts(*objects) -> List[str]:
    texts: List[str] = []
    seen = set()
    for obj in objects:
        fn = getattr(obj, "shot_text_inventory", None)
        if not callable(fn):
            continue
        try:
            for value in fn():
                text = str(value or "").strip()
                if text and text not in seen:
                    seen.add(text)
                    texts.append(text)
        except Exception:
            continue
    return texts


def _collect_visible_texts(root) -> List[str]:
    """Collect user-visible text from a rendered preview widget tree (for audits/tests)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractItemView,
        QComboBox,
        QGroupBox,
        QLabel,
        QLineEdit,
        QListWidget,
        QPlainTextEdit,
        QTabBar,
        QTableWidget,
        QTextEdit,
        QTreeWidget,
        QTreeWidgetItem,
        QWidget,
    )

    texts: List[str] = []
    seen = set()

    def add(value) -> None:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            texts.append(text)

    for obj in (root,):
        fn = getattr(obj, "shot_text_inventory", None)
        if callable(fn):
            try:
                for value in fn():
                    add(value)
            except Exception:
                pass

    widgets = [root] + list(root.findChildren(QWidget))
    for widget in widgets:
        try:
            if widget is not root and not widget.isVisibleTo(root):
                continue
        except Exception:
            pass
        try:
            if isinstance(widget, QTabBar):
                for idx in range(widget.count()):
                    add(widget.tabText(idx))
            elif isinstance(widget, QLabel):
                add(widget.text())
            elif isinstance(widget, QAbstractButton):
                add(widget.text())
            elif isinstance(widget, QGroupBox):
                add(widget.title())
            elif isinstance(widget, QComboBox):
                add(widget.currentText())
                add(widget.placeholderText() if hasattr(widget, "placeholderText") else "")
            elif isinstance(widget, QLineEdit):
                add(widget.text())
                add(widget.placeholderText())
            elif isinstance(widget, (QTextEdit, QPlainTextEdit)):
                add(widget.toPlainText())
            elif isinstance(widget, QListWidget):
                for idx in range(min(widget.count(), 24)):
                    item = widget.item(idx)
                    if item is not None:
                        add(item.text())
            elif isinstance(widget, QTreeWidget):
                def walk(item: QTreeWidgetItem) -> None:
                    add(item.text(0))
                    for col in range(1, min(4, item.columnCount())):
                        add(item.text(col))
                    for child_idx in range(min(item.childCount(), 8)):
                        walk(item.child(child_idx))

                for idx in range(min(widget.topLevelItemCount(), 12)):
                    walk(widget.topLevelItem(idx))
            elif isinstance(widget, QTableWidget):
                for col in range(min(widget.columnCount(), 8)):
                    header = widget.horizontalHeaderItem(col)
                    if header is not None:
                        add(header.text())
                for row in range(min(widget.rowCount(), 12)):
                    for col in range(min(widget.columnCount(), 8)):
                        item = widget.item(row, col)
                        if item is not None:
                            add(item.text())
            elif isinstance(widget, QAbstractItemView):
                model = widget.model()
                if model is not None:
                    for row in range(min(model.rowCount(), 12)):
                        for col in range(min(model.columnCount(), 6)):
                            idx = model.index(row, col)
                            value = idx.data(Qt.ItemDataRole.DisplayRole)
                            if isinstance(value, str):
                                add(value)
        except Exception:
            continue
    return texts


def render_one(widget_rec: Dict[str, Any], lang: str, meta: Dict[str, Dict[str, Dict[str, Any]]],
               nav_index: Dict[str, Dict[str, Any]], *, write: bool = True,
               site_dir: Path = SITE_DIR) -> Dict[str, Any]:
    from examples.liber_gallery.preview_i18n import (
        collect_cjk_texts,
        localize_widget_tree_en,
        preview_language_context,
    )

    wid = str(widget_rec["id"])
    rel_expected = str(widget_rec["expectedPath"])
    if lang == "en":
        rel_out = "assets/en/" + rel_expected[len("assets/"):]
    else:
        rel_out = rel_expected
    out_path = site_dir / rel_out

    meta_lang = meta.get(lang, {}).get(wid)
    name = str(widget_rec.get("nameEn") if lang == "en" else widget_rec.get("name") or wid)
    origin = str(widget_rec.get("origin") or "custom")
    item, exact_match = _match_curated(widget_rec, nav_index)
    if item is not None and not exact_match and _resolve_widget_class(widget_rec, meta_lang) is not None:
        # Alias-only navigation matches (e.g. PrimaryPushButton -> PushButton
        # family demo) render the exact fluentkit class instead of reusing the
        # parent family preview.
        item = None
    item_target_key = str((item or {}).get("targetKey") or "")
    item_unsplit = bool(item) and not item_target_key
    wide = bool(
        (item and str(item.get("itemId") or "") in WIDE_ITEM_IDS)
        or (
            item_unsplit
            and (
                str(item.get("kind") or "") == "composite"
                or str(item.get("previewFactory") or "") in WIDE_FACTORIES
            )
        )
        or (str(widget_rec.get("category")) in ("windows",) and wid not in COMPACT_DEDICATED_IDS)
        or (wid in DEDICATED_WIDE_IDS)
    )

    category = str((meta_lang or {}).get("page", {}).get("title") or (widget_rec.get("categoryTitle") if lang == "zh" else widget_rec.get("category") or ""))
    group = str((meta_lang or {}).get("group", {}).get("title") or (widget_rec.get("subcategoryTitle") if lang == "zh" else ""))

    t0 = time.monotonic()
    source = ""
    evidence: Dict[str, Any] = {}
    body = None
    root = None
    audit_remaining: List[str] = []
    shot_audit_texts: List[str] = []
    visible_texts: List[str] = []
    width = height = nbytes = 0
    digest = ""
    try:
        _apply_theme()
        viewcube_patch = None
        if wid == "scene-viewer-page":
            try:
                from contextlib import nullcontext

                from scripts import shots_liber

                viewcube_patch = shots_liber._viewcube_patch_cm()(lang == "en")
            except Exception:
                viewcube_patch = None
        if viewcube_patch is None:
            from contextlib import nullcontext

            viewcube_patch = nullcontext()
        with preview_language_context(lang), viewcube_patch:
            # 0) Dedicated FluentKit widget preview (visual controls without a curated Gallery entry)
            shot_factory = _dedicated_shot_factory(wid)
            if shot_factory is not None:
                try:
                    body = shot_factory()
                    source = f"preview:{wid}"
                    item = None
                except Exception as exc:
                    evidence["previewError"] = f"{type(exc).__name__}: {exc}"
                    body = None
            # 1) Curated Gallery preview
            if body is None and item is not None:
                try:
                    body = _create_curated_preview(item)
                    if _is_fallback_preview(body):
                        _cleanup_widget(body)
                        body = None
                    else:
                        source = f"curated:{item.get('itemId')}"
                except Exception as exc:
                    evidence["curatedError"] = f"{type(exc).__name__}: {exc}"
                    body = None
            # 2) Direct fluentkit widget instance
            if body is None:
                cls = _resolve_widget_class(widget_rec, meta_lang)
                if cls is not None:
                    try:
                        candidate = _build_class_body(cls, cls.__name__, lang)
                        if candidate is not None:
                            body = candidate
                            source = f"class:{cls.__name__}"
                    except Exception as exc:
                        evidence["classError"] = f"{type(exc).__name__}: {exc}"
                        body = None
            # 3) Every control must resolve to a real FluentKit visual preview
            if body is None:
                raise RuntimeError(f"No visual preview resolved for {wid} ({lang})")

            body.setObjectName("WidgetShotBody")
            root = _build_host(
                widget_rec,
                body,
                lang,
                name=name,
                origin=origin,
                category=category,
                group=group,
                wide=wide,
            )
            root.show()
            _flush(140)
            evidence.update(_prepare_special_body(widget_rec, item, body, lang))
            if lang == "en":
                localize_widget_tree_en(body)
                _flush(80)
                _scrub_cjk_tree_en(body, name)
                _flush(60)
                localize_widget_tree_en(body)
                _flush(40)
            root.adjustSize()
            hint = root.sizeHint().height()
            if wide:
                height = max(WIDE_HEIGHT, min(MAX_HEIGHT, hint if hint > 0 else WIDE_HEIGHT))
            else:
                height = max(MIN_HEIGHT, min(MAX_HEIGHT, hint if hint > 0 else 420))
            root.setFixedHeight(height)
            root.layout().activate()
            _flush(120)
            shot_audit_texts = _collect_shot_audit_texts(body, root)
            if lang == "en":
                audit_remaining = collect_cjk_texts(root, visible_only=True)
                residual_extra = [s for s in shot_audit_texts if _has_cjk(s)]
                if audit_remaining or residual_extra:
                    _scrub_cjk_tree_en(root, name)
                    _flush(50)
                    shot_audit_texts = _collect_shot_audit_texts(body, root)
                    audit_remaining = collect_cjk_texts(root, visible_only=True) + [s for s in shot_audit_texts if _has_cjk(s)]

            visible_texts = _collect_visible_texts(root)

            if write:
                width, height, nbytes, digest = _save_png(root, out_path)
            else:
                width, height, nbytes, digest = root.width(), root.height(), 0, ""
    finally:
        if body is not None and body is not root:
            _cleanup_widget(body)
        if root is not None:
            _cleanup_widget(root)

    rec: Dict[str, Any] = {
        "id": wid,
        "language": lang,
        "path": rel_out,
        "source": source,
        "width": int(width),
        "height": int(height),
        "bytes": int(nbytes),
        "sha256": digest,
        "cjkRemaining": list(audit_remaining),
        "elapsedSec": round(time.monotonic() - t0, 2),
    }
    if shot_audit_texts:
        rec["shotAuditCount"] = len(shot_audit_texts)
        rec["shotAuditTexts"] = shot_audit_texts[:160]
    if visible_texts:
        rec["visibleTexts"] = visible_texts[:200]
    rec.update(evidence)
    return rec


def _update_asset_dims(site_dir: Path = SITE_DIR) -> int:
    raw = ASSET_DIMS_PATH.read_text(encoding="utf-8")
    m = re.search(r"window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\})\s*;?\s*$", raw)
    if not m:
        raise RuntimeError("Unexpected asset-dims.js format")
    dims: Dict[str, List[int]] = json.loads(m.group(1))
    assets = site_dir / "assets"
    for key in list(dims.keys()):
        if key.startswith(("assets/widgets/", "assets/en/")):
            target = site_dir / key
            if not target.exists():
                dims.pop(key, None)
    for sub in ("widgets", "en"):
        sub_dir = assets / sub
        if not sub_dir.is_dir():
            continue
        for png in sorted(sub_dir.rglob("*.png")):
            data = png.read_bytes()
            if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
                continue
            width = int.from_bytes(data[16:20], "big")
            height = int.from_bytes(data[20:24], "big")
            rel = png.relative_to(site_dir).as_posix()
            dims[rel] = [width, height]
    ordered = {k: dims[k] for k in sorted(dims)}
    ASSET_DIMS_PATH.write_text(
        "window.ASSET_DIMS = " + json.dumps(ordered, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
        newline="\n",
    )
    return len(ordered)


def _write_report(records: List[Dict[str, Any]], site_dir: Path = SITE_DIR) -> None:
    clean_records = []
    for rec in records:
        item = dict(rec)
        item.pop("elapsedSec", None)
        clean_records.append(item)
    payload = {
        "schema": 1,
        "generatedBy": "scripts/render_widget_screenshots.py",
        "widthSpec": {"standard": WIDTH_STANDARD, "wide": WIDTH_WIDE, "minHeight": MIN_HEIGHT, "maxHeight": MAX_HEIGHT},
        "records": clean_records,
    }
    REPORT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render zh/en per-widget screenshots for the docs-site manifest.")
    parser.add_argument("--only", default="", help="Comma-separated manifest widget ids to render")
    parser.add_argument("--lang", choices=("both", "zh", "en"), default="both")
    parser.add_argument("--site-dir", type=Path, default=SITE_DIR)
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Print resolution plan without rendering")
    args = parser.parse_args(argv)

    manifest = _load_manifest()
    widgets = list(manifest["widgets"])
    if args.only.strip():
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        widgets = [w for w in widgets if str(w["id"]) in wanted]
    langs = ["zh", "en"] if args.lang == "both" else [args.lang]

    if args.dry_run:
        nav_index = _build_nav_index()
        meta = _widget_meta()
        for w in widgets:
            if _dedicated_shot_factory(str(w["id"])) is not None:
                print(f"{w['id']}\tpreview:{w['id']}")
                continue
            item, exact = _match_curated(w, nav_index)
            if item is not None and not exact and _resolve_widget_class(w, meta["zh"].get(str(w["id"]))) is not None:
                item = None
            if item is not None:
                print(f"{w['id']}\tcurated:{item.get('itemId')}")
            else:
                cls = _resolve_widget_class(w, meta["zh"].get(str(w["id"])))
                if cls is not None:
                    print(f"{w['id']}\tclass:{cls.__name__}")
                else:
                    print(f"{w['id']}\tunresolved")
        return 0

    _init_qt()
    _install_en_supplement()
    nav_index = _build_nav_index()
    meta = _widget_meta()

    total = len(widgets) * len(langs)
    idx = 0
    records: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    for widget in widgets:
        for lang in langs:
            idx += 1
            wid = str(widget["id"])
            print(f"[{idx}/{total}] {lang} {wid} ...", flush=True)
            try:
                rec = render_one(widget, lang, meta, nav_index, write=True, site_dir=args.site_dir)
                records.append(rec)
                rem = rec.get("cjkRemaining") or []
                if rem:
                    errors.append({"id": wid, "language": lang, "error": f"CJK remains: {rem[:3]}"})
                    print(f"    AUDIT FAIL: {rem[:3]}", flush=True)
                else:
                    print(
                        f"    OK {rec['path']} {rec['width']}x{rec['height']} {rec['bytes']}B {rec['source']}",
                        flush=True,
                    )
            except Exception as exc:
                err = {"id": wid, "language": lang, "error": f"{type(exc).__name__}: {exc}"}
                errors.append(err)
                print(f"    FAIL: {err['error']}", flush=True)
                traceback.print_exc()

    if not args.no_report:
        if args.only.strip() and REPORT_PATH.exists():
            try:
                existing = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
                merged = {(str(r["id"]), str(r["language"])): r for r in existing.get("records", [])}
            except Exception:
                merged = {}
            for rec in records:
                merged[(str(rec["id"]), str(rec["language"]))] = rec
            ordered = []
            for widget in manifest["widgets"]:
                for lang in ("zh", "en"):
                    key = (str(widget["id"]), lang)
                    if key in merged:
                        ordered.append(merged[key])
            _write_report(ordered, args.site_dir)
        else:
            _write_report(records, args.site_dir)
        print(f"Wrote {REPORT_PATH.relative_to(REPO_ROOT)}")
    dims_count = _update_asset_dims(args.site_dir)
    print(f"Updated asset-dims.js entries: {dims_count}")
    print(f"\nDone: {len(records)} captured, {len(errors)} failed/audit errors.")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
