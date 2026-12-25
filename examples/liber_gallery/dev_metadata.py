# coding:utf-8
"""Pure-Python versioned metadata mapping, validation, and release info for M17.

This module MUST remain pure Python (no Qt, NumPy, Vispy, or WebEngine imports
at module level) so minimal environments, CI, and documentation pipelines can
safely import and validate the catalog without instantiating widgets.

It bridges the existing 53 Gallery entries (17 official + 5 enhanced + 31 custom)
to the G1-G5 functional category taxonomy (13 functional types) without mutating
existing ``categoryId`` / ``pageId`` documentation routes.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import struct
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .catalog import ALL_ENTRIES, CATALOG, CATEGORIES, CATEGORY_MAP, OFFICIAL_DEMOS


METADATA_SCHEMA_VERSION = "1.0.0"
VALID_ORIGINS = frozenset({"official", "enhanced", "custom"})
VALID_KINDS = frozenset({"control", "family", "composite"})

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_SITE_DIR = REPO_ROOT / "docs" / "site"

# G1-G5 proposed 13 functional categories (desktop navigation taxonomy only;
# original docs/site categoryId / pageId routes remain untouched).
FUNCTIONAL_TYPES: List[Dict[str, str]] = [
    {"id": "input", "label": "输入", "description": "数值、单位、路径、按钮、选择、日期时间、文本与颜色输入控件。"},
    {"id": "layout", "label": "布局", "description": "流式/自适应排列、分栏、停靠、滚动与列表详情布局。"},
    {"id": "cards", "label": "卡片与设置", "description": "卡片容器与设置项控件。"},
    {"id": "data", "label": "数据与表单", "description": "列表、树、表格、数据网格、属性表、表单与文件管理组合页。"},
    {"id": "navigation", "label": "导航", "description": "导航栏、面包屑、选项卡及分段控件。"},
    {"id": "command", "label": "菜单与命令", "description": "命令栏、命令面板、工具面板与菜单栏。"},
    {"id": "windows", "label": "窗口", "description": "抽屉窗口、Hybrid 混合窗口、顶部导航窗口与 Fluent 窗口家族。"},
    {"id": "feedback", "label": "反馈与弹窗", "description": "状态视图、徽标、进度、对话框与浮出提示。"},
    {"id": "icons", "label": "图标", "description": "FluentIcon、AntDesignIcon 与 DrawIcon 图标库浏览。"},
    {"id": "appearance", "label": "外观与媒体", "description": "材质、排版标签、头像、图片与多媒体播放。"},
    {"id": "charts", "label": "图表", "description": "ECharts 可视化与图表管理。"},
    {"id": "drawing", "label": "绘图与三维", "description": "二维绘制、三维场景、属性联动、图层与测量。"},
    {"id": "ai", "label": "AI 对话", "description": "原生与 Web 流式对话、工具调用、审批、Diff 与引用。"},
]

FUNCTIONAL_TYPE_MAP: Dict[str, Dict[str, str]] = {t["id"]: t for t in FUNCTIONAL_TYPES}
VALID_TYPE_IDS = frozenset(FUNCTIONAL_TYPE_MAP.keys())

# Primary mapping: existing 53 entryId -> G1 typeId, kind, docPageId, optional split items.
# Preserves original entryId, categoryId, and docs/site pageId routes.
_ENTRY_TYPE_ASSIGNMENTS: Dict[str, Tuple[str, str, str, Tuple[str, ...]]] = {
    # entry_id -> (typeId, kind, docPageId, aliases)
    # ---- input (9) ----
    "number-box": ("input", "control", "liber-input", ("数值输入", "数字框", "步进")),
    "unit-spin-box": ("input", "control", "liber-input", ("单位换算", "工程数值")),
    "path-picker": ("input", "control", "liber-input", ("路径选择", "文件选择")),
    "chat-input": ("input", "control", "liber-input", ("对话输入", "AI 输入框")),
    "enhanced-inputs": ("input", "family", "liber-input", ("LabelLineEdit", "ClickableSlider", "ToolTipSlider")),
    "color-pickers": ("input", "family", "liber-input", ("颜色选择器", "取色器")),
    "official-basic-input": ("input", "family", "buttons", ("PushButton", "CheckBox", "Slider", "ComboBox")),
    "official-date-time": ("input", "family", "date-time", ("DatePicker", "TimePicker", "CalendarPicker")),
    "official-text": ("input", "family", "text-inputs", ("LineEdit", "SearchLineEdit", "PasswordLineEdit")),
    # ---- layout (6) ----
    "adaptive-layout": ("layout", "family", "liber-layout", ("AdaptiveLayout", "AdaptiveGridLayout")),
    "list-details-view": ("layout", "control", "liber-layout", ("列表详情", "主从视图")),
    "fluent-dock-widget": ("layout", "control", "liber-layout", ("停靠面板", "Dock")),
    "fluent-splitter": ("layout", "family", "liber-layout", ("FluentSplitter", "DragOnlySplitter", "分割器")),
    "official-layout": ("layout", "family", "cards-layout", ("FlowLayout", "流式布局")),
    "official-scroll": ("layout", "family", "tabs-scroll", ("ScrollArea", "SmoothScrollArea")),
    # ---- cards (1 primary + supplement split) ----
    "official-settings": ("cards", "family", "settings", ("SettingCard", "SwitchSettingCard", "RangeSettingCard")),
    # ---- data (6) ----
    "file-manager-page": ("data", "composite", "liber-data", ("文件管理页", "数据管理组合页")),
    "sortable-table": ("data", "control", "liber-data", ("可排序表格", "TableWidget")),
    "fluent-data-grid": ("data", "control", "liber-data", ("数据网格", "DataGrid")),
    "property-grid": ("data", "control", "liber-data", ("属性表", "属性网格")),
    "fluent-form": ("data", "control", "liber-data", ("表单", "校验表单")),
    "official-view": ("data", "family", "data-views", ("ListView", "TreeView", "TableView")),
    # ---- navigation (2) ----
    "top-navigation-bar": ("navigation", "control", "liber-navigation", ("顶部导航栏", "轻量模式")),
    "official-navigation": ("navigation", "family", "navigation-widgets", ("Pivot", "SegmentedWidget", "BreadcrumbBar")),
    # ---- command (6) ----
    "command-bar": ("command", "control", "liber-command", ("命令栏", "工具栏")),
    "command-palette": ("command", "control", "liber-command", ("命令面板", "CommandManager")),
    "command-bar-variants": ("command", "family", "liber-command", ("VerticalCommandBar", "ResponsiveCommandBar")),
    "tool-panel": ("command", "family", "liber-command", ("VerticalToolPanel", "ToolPanelViews")),
    "menu-bar": ("command", "control", "liber-navigation", ("菜单栏", "MenuBarItem")),
    "official-menus": ("command", "family", "flyout-menu", ("RoundMenu", "CommandBar", "Menu")),
    # ---- windows (4) ----
    "drawer-window": ("windows", "control", "liber-windows", ("抽屉窗口", "Drawer")),
    "hybrid-window": ("windows", "control", "liber-windows", ("Hybrid 窗口", "QML 混合窗口")),
    "top-navigation-window": ("windows", "control", "liber-navigation", ("顶部导航窗口", "TopNavigationFluentWindow")),
    "official-windows": ("windows", "family", "windows", ("FluentWindow", "MSFluentWindow")),
    # ---- feedback (4) ----
    "state-feedback": ("feedback", "family", "liber-feedback", ("StateView", "EmptyState", "Skeleton")),
    "status-indicators": ("feedback", "family", "liber-feedback", ("StatusBadge", "Tag", "StatusBar")),
    "official-status-info": ("feedback", "family", "feedback", ("InfoBar", "InfoBadge", "ProgressBar")),
    "official-dialogs": ("feedback", "family", "dialogs", ("MessageBox", "Flyout", "TeachingTip")),
    # ---- icons (2) ----
    "extra-icons": ("icons", "family", "liber-icons", ("AntDesignIcon", "DrawIcon", "FluentIcon")),
    "official-icons": ("icons", "family", "labels-icons", ("FluentIcon", "图标库")),
    # ---- appearance (3) ----
    "official-material": ("appearance", "family", "material-media", ("Acrylic", "Mica", "材质")),
    "official-labels-avatars": ("appearance", "family", "labels-icons", ("DisplayLabel", "AvatarWidget", "ImageLabel")),
    "official-media": ("appearance", "family", "material-media", ("MediaPlayer", "VideoWidget")),
    # ---- charts (1) ----
    "echarts-chart": ("charts", "control", "liber-charts", ("EChartsWidget", "ChartManager", "图表")),
    # ---- drawing (4) ----
    "scene-viewer-page": ("drawing", "composite", "liber-drawing", ("三维文件查看器", "SceneView")),
    "scene-property-panel": ("drawing", "control", "liber-drawing", ("ScenePropertyPanel", "ScenePropertyBinder")),
    "scene-overlays-measure": ("drawing", "family", "liber-drawing", ("LayerPanel", "测量工具", "视角辅助")),
    "vispy-2d-3d-drawing": ("drawing", "family", "liber-drawing", ("VispyWidget2D", "VispyWidget3D", "DrawingView")),
    # ---- ai (4) ----
    "assistant-panel": ("ai", "control", "liber-ai", ("AI 助手面板", "流式助手")),
    "ai-cards-diff": ("ai", "family", "liber-ai", ("ToolCallCard", "DiffView", "ApprovalCard", "CitationView")),
    "chat-streaming-web": ("ai", "control", "liber-ai", ("StreamingChatView", "WebEngine 对话")),
    "chat-native": ("ai", "family", "liber-ai", ("ChatConversationView", "CodeBlockWidget", "ChatBubble")),
    # ---- cross-category official supplement (1) ----
    "official-supplement": ("cards", "family", "cards-layout", ("官方控件补齐集", "HeaderCardWidget", "ElevatedCardWidget")),
}

# Verified real module paths for catalog entries that use shorthand " / " notation
# or outdated module strings in catalog.py (catalog.py itself is left untouched).
_VERIFIED_MODULE_PATHS: Dict[str, Tuple[str, ...]] = {
    "command-palette": ("qfluentwidgets.components.widgets.command_manager", "qfluentwidgets.components.widgets.command_palette"),
    "fluent-dock-widget": ("qfluentwidgets.components.layout.fluent_dock_widget",),
    "state-feedback": ("qfluentwidgets.components.widgets.state_view", "qfluentwidgets.components.widgets.skeleton"),
    "status-indicators": (
        "qfluentwidgets.components.widgets.status_badge",
        "qfluentwidgets.components.widgets.tag",
        "qfluentwidgets.components.widgets.status_bar",
    ),
    "ai-cards-diff": ("qfluentwidgets.components.widgets.ai_cards", "qfluentwidgets.components.widgets.diff_view"),
    "enhanced-inputs": ("qfluentwidgets.components.widgets.line_edit", "qfluentwidgets.components.widgets.slider"),
    "color-pickers": (
        "qfluentwidgets.components.dialog_box.circle_color_picker",
        "qfluentwidgets.components.dialog_box.screen_color_picker",
        "qfluentwidgets.components.dialog_box.color_palette",
    ),
    "top-navigation-window": ("qfluentwidgets.window.fluent_window",),
    "command-bar-variants": (
        "qfluentwidgets.components.widgets.command_bar",
        "qfluentwidgets.components.widgets.command_bar_views",
    ),
    "tool-panel": (
        "qfluentwidgets.components.widgets.tool_panel",
        "qfluentwidgets.components.widgets.tool_panel_views",
    ),
    "fluent-splitter": ("qfluentwidgets.components.layout.splitter",),
}

# Cross-category split items mapped from ``official-supplement`` per G1 section 3.3.
OFFICIAL_SUPPLEMENT_ITEMS: List[Dict[str, object]] = [
    {"itemId": "official-supplement/model-combo-box", "entryId": "official-supplement", "typeId": "input", "displayName": "ModelComboBox", "targetKey": "model-combo-box", "kind": "control", "aliases": ["模型下拉框"]},
    {"itemId": "official-supplement/plain-text-edit", "entryId": "official-supplement", "typeId": "input", "displayName": "PlainTextEdit", "targetKey": "plain-text-edit", "kind": "control", "aliases": ["多行文本框"]},
    {"itemId": "official-supplement/acrylic-line-edit", "entryId": "official-supplement", "typeId": "input", "displayName": "AcrylicLineEdit", "targetKey": "acrylic-line-edit", "kind": "control", "aliases": ["亚克力输入框"]},
    {"itemId": "official-supplement/acrylic-combo-box", "entryId": "official-supplement", "typeId": "input", "displayName": "AcrylicComboBox", "targetKey": "acrylic-combo-box", "kind": "control", "aliases": ["亚克力下拉框"]},
    {"itemId": "official-supplement/elevated-card-widget", "entryId": "official-supplement", "typeId": "cards", "displayName": "ElevatedCardWidget", "targetKey": "elevated-card-widget", "kind": "control", "aliases": ["浮雕卡片"]},
    {"itemId": "official-supplement/header-card-widget", "entryId": "official-supplement", "typeId": "cards", "displayName": "HeaderCardWidget", "targetKey": "header-card-widget", "kind": "control", "aliases": ["标题卡片"]},
    {"itemId": "official-supplement/adaptive-flow-layout", "entryId": "official-supplement", "typeId": "layout", "displayName": "AdaptiveFlowLayout", "targetKey": "adaptive-flow-layout", "kind": "control", "aliases": ["自适应流式布局"]},
    {"itemId": "official-supplement/transition-stacked-widget", "entryId": "official-supplement", "typeId": "layout", "displayName": "TransitionStackedWidget", "targetKey": "transition-stacked-widget", "kind": "control", "aliases": ["过渡堆叠容器"]},
    {"itemId": "official-supplement/navigation-interface", "entryId": "official-supplement", "typeId": "navigation", "displayName": "NavigationInterface", "targetKey": "navigation-interface", "kind": "control", "aliases": ["导航界面"]},
    {"itemId": "official-supplement/navigation-panel", "entryId": "official-supplement", "typeId": "navigation", "displayName": "NavigationPanel", "targetKey": "navigation-panel", "kind": "control", "aliases": ["导航面板"]},
    {"itemId": "official-supplement/dot-info-badge", "entryId": "official-supplement", "typeId": "feedback", "displayName": "DotInfoBadge", "targetKey": "dot-info-badge", "kind": "control", "aliases": ["圆点徽标"]},
    {"itemId": "official-supplement/icon-info-badge", "entryId": "official-supplement", "typeId": "feedback", "displayName": "IconInfoBadge", "targetKey": "icon-info-badge", "kind": "control", "aliases": ["图标徽标"]},
    {"itemId": "official-supplement/folder-list-dialog", "entryId": "official-supplement", "typeId": "feedback", "displayName": "FolderListDialog", "targetKey": "folder-list-dialog", "kind": "control", "aliases": ["文件夹列表对话框"]},
    {"itemId": "official-supplement/system-tray-menu", "entryId": "official-supplement", "typeId": "command", "displayName": "SystemTrayMenu", "targetKey": "system-tray-menu", "kind": "control", "aliases": ["托盘菜单"]},
    {"itemId": "official-supplement/acrylic-menu", "entryId": "official-supplement", "typeId": "command", "displayName": "AcrylicMenu", "targetKey": "acrylic-menu", "kind": "control", "aliases": ["亚克力菜单"]},
    {"itemId": "official-supplement/text-browser", "entryId": "official-supplement", "typeId": "appearance", "displayName": "TextBrowser", "targetKey": "text-browser", "kind": "control", "aliases": ["富文本浏览器"]},
]

# Known optional dependencies and their importable module probes.
OPTIONAL_DEP_GROUPS: Dict[str, Tuple[str, ...]] = {
    "numpy": ("numpy",),
    "vispy": ("vispy", "numpy"),
    "charts": ("PySide6.QtWebEngineWidgets", "numpy"),
    "webengine": ("PySide6.QtWebEngineWidgets",),
    "full": ("scipy", "PIL", "colorthief", "vispy", "numpy"),
}


def _extract_module_version(py_path: Path) -> Optional[str]:
    """Statically parse ``__version__ = '...'`` from a Python file without executing it."""
    if not py_path.exists():
        return None
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        return node.value.value
    return None


def _file_imports_version_module(py_path: Path) -> bool:
    """Return True if ``py_path`` re-exports ``__version__`` from ``._version``."""
    if not py_path.exists():
        return False
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "_version":
            if any(alias.name == "__version__" for alias in node.names):
                return True
    return False


def _setup_uses_read_version(setup_py: Path) -> bool:
    """Return True if ``setup.py`` delegates version lookup to ``_read_version()``."""
    if not setup_py.exists():
        return False
    tree = ast.parse(setup_py.read_text(encoding="utf-8"), filename=str(setup_py))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "version" and isinstance(kw.value, ast.Call):
                    func = kw.value.func
                    if isinstance(func, ast.Name) and func.id == "_read_version":
                        return True
    return False


def read_static_version(repo_root: Path = REPO_ROOT) -> Dict[str, Optional[str]]:
    """Read package version statically from _version.py, setup.py, __init__.py, and CHANGELOG.md.

    Supports both:
    - M10 unified source: ``qfluentwidgets/_version.py`` + ``_read_version()`` + ``from ._version import __version__``
    - Legacy literal source: literal ``version=...`` in ``setup.py`` and ``__version__ = ...`` in ``__init__.py``

    Never imports Qt or executes package setup code.
    """
    version_py = repo_root / "qfluentwidgets" / "_version.py"
    version_file_val = _extract_module_version(version_py)

    setup_version: Optional[str] = None
    setup_py = repo_root / "setup.py"
    if setup_py.exists():
        tree = ast.parse(setup_py.read_text(encoding="utf-8"), filename=str(setup_py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "version" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        setup_version = kw.value.value
                        break
        if setup_version is None and version_file_val is not None and _setup_uses_read_version(setup_py):
            setup_version = version_file_val

    init_py = repo_root / "qfluentwidgets" / "__init__.py"
    init_version = _extract_module_version(init_py)
    if init_version is None and version_file_val is not None and _file_imports_version_module(init_py):
        init_version = version_file_val

    changelog_version: Optional[str] = None
    changelog = repo_root / "CHANGELOG.md"
    if changelog.exists():
        text = changelog.read_text(encoding="utf-8")
        m = re.search(r"^#{1,2}\s+v?(\d+\.\d+\.\d+(?:\.?(?:post|a|b|rc)\d+)?)", text, re.MULTILINE)
        if m:
            changelog_version = m.group(1)

    return {
        "version_py": version_file_val,
        "setup_py": setup_version,
        "init_py": init_version,
        "changelog_head": changelog_version,
        "source": "qfluentwidgets/_version.py" if version_file_val is not None else "literal",
    }


def read_git_commit(repo_root: Path = REPO_ROOT) -> str:
    """Return short HEAD commit SHA if available, else 'unknown'."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return "unknown"


def _extract_symbols_from_import(import_stmt: str) -> List[str]:
    """Parse explicit imported symbol names from an ``importPath`` string."""
    symbols: List[str] = []
    for part in str(import_stmt).split(";"):
        stmt = part.strip()
        if not stmt:
            continue
        m = re.match(r"from\s+[\w.]+\s+import\s+(.+)", stmt)
        if m:
            for item in m.group(1).split(","):
                name = item.strip().strip("()")
                if " as " in name:
                    name = name.split(" as ", 1)[0].strip()
                if name and name != "*" and re.match(r"^[A-Za-z_]\w*$", name):
                    symbols.append(name)
    return symbols


def build_versioned_metadata(
    *,
    entries: Optional[Sequence[Dict[str, Any]]] = None,
    assignments: Optional[Dict[str, Tuple[str, str, str, Tuple[str, ...]]]] = None,
    supplement_items: Optional[Sequence[Dict[str, Any]]] = None,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Build the versioned M17 metadata record connecting all entries to G1-G5 & docs."""
    src_entries = list(entries) if entries is not None else list(ALL_ENTRIES)
    src_assign = assignments if assignments is not None else _ENTRY_TYPE_ASSIGNMENTS
    src_supp = list(supplement_items) if supplement_items is not None else list(OFFICIAL_SUPPLEMENT_ITEMS)

    versions = read_static_version(repo_root)
    pkg_version = versions.get("init_py") or versions.get("setup_py") or "0.0.0"

    nav_items: List[Dict[str, Any]] = []
    entry_mappings: Dict[str, Dict[str, Any]] = {}

    for entry in src_entries:
        eid = str(entry["id"])
        origin = str(entry.get("origin", "custom"))
        old_cat_id = str(entry.get("categoryId", ""))
        assigned = src_assign.get(eid)
        if assigned is not None:
            type_id, kind, doc_page_id, aliases = assigned
        else:
            type_id, kind, doc_page_id, aliases = ("", "control", "", ())

        old_cat = CATEGORY_MAP.get(old_cat_id)
        if old_cat and old_cat.get("pageId") and origin != "official":
            doc_page_id = str(old_cat["pageId"])

        doc_anchor = eid if origin != "official" else eid.replace("official-", "")
        imported_symbols = _extract_symbols_from_import(str(entry.get("importPath", "")))
        extra_dep = str(entry.get("extraDep", "")).strip()

        record: Dict[str, Any] = {
            "entryId": eid,
            "itemId": eid,
            "title": str(entry.get("title", "")),
            "origin": origin,
            "typeId": type_id,
            "kind": kind,
            "legacyCategoryId": old_cat_id,
            "docPageId": doc_page_id,
            "docAnchor": doc_anchor,
            "screenshot": str(entry.get("screenshot", "")).strip(),
            "module": str(entry.get("module", "")).strip(),
            "importPath": str(entry.get("importPath", "")).strip(),
            "exportedSymbols": imported_symbols,
            "signature": str(entry.get("signature", "")).strip(),
            "methods": str(entry.get("methods", "")).strip(),
            "signals": str(entry.get("signals", "")).strip(),
            "previewFactory": str(entry.get("previewFactory", "")).strip(),
            "extraDep": extra_dep,
            "isComposite": bool(entry.get("isComposite", False)),
            "hasCode": bool(str(entry.get("code", "")).strip()),
            "aliases": list(aliases),
            "sinceVersion": pkg_version if origin != "official" else "upstream",
            "sourceStatus": "workspace",
        }
        entry_mappings[eid] = record
        nav_items.append(
            {
                "itemId": eid,
                "entryId": eid,
                "typeId": type_id,
                "displayName": record["title"],
                "origin": origin,
                "kind": kind,
                "targetKey": eid,
                "snippetKey": eid,
                "aliases": list(aliases),
            }
        )

    for supp in src_supp:
        nav_items.append(
            {
                "itemId": str(supp["itemId"]),
                "entryId": str(supp["entryId"]),
                "typeId": str(supp["typeId"]),
                "displayName": str(supp["displayName"]),
                "origin": "official",
                "kind": str(supp.get("kind", "control")),
                "targetKey": str(supp.get("targetKey", "")),
                "snippetKey": str(supp.get("targetKey", "")),
                "aliases": list(supp.get("aliases", ())),
            }
        )

    origin_counts = {
        "official": sum(1 for e in src_entries if str(e.get("origin")) == "official"),
        "enhanced": sum(1 for e in src_entries if str(e.get("origin")) == "enhanced"),
        "custom": sum(1 for e in src_entries if str(e.get("origin")) == "custom"),
    }

    return {
        "schemaVersion": METADATA_SCHEMA_VERSION,
        "packageName": "PySide6-Fluent-Widgets-Liber",
        "packageVersion": pkg_version,
        "versions": versions,
        "gitCommit": read_git_commit(repo_root),
        "legacyCategoryCount": len(CATEGORIES),
        "functionalTypeCount": len(FUNCTIONAL_TYPES),
        "functionalTypes": [dict(t) for t in FUNCTIONAL_TYPES],
        "entryCount": len(src_entries),
        "navItemCount": len(nav_items),
        "originCounts": origin_counts,
        "entries": entry_mappings,
        "navItems": nav_items,
    }


def _read_js_json_array(js_path: Path, global_name: str) -> List[Dict[str, Any]]:
    if not js_path.exists():
        return []
    raw = js_path.read_text(encoding="utf-8")
    m = re.search(rf"window\.{re.escape(global_name)}\s*=\s*(\[[\s\S]*\])\s*;?\s*$", raw)
    if m:
        try:
            parsed = json.loads(m.group(1))
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
    # JS object-literal files (e.g. data-official.js, data-custom.js, data-guides.js):
    # parse safely via Node vm sandbox when available, otherwise regex-extract top-level page IDs.
    try:
        script = (
            "const fs=require('fs'),vm=require('vm');"
            "const s={window:{}};"
            "vm.createContext(s);"
            f"vm.runInContext(fs.readFileSync({json.dumps(str(js_path))},'utf8'),s);"
            f"console.log(JSON.stringify(s.window[{json.dumps(global_name)}]||[]));"
        )
        res = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            parsed = json.loads(res.stdout)
            if isinstance(parsed, list):
                return parsed
    except Exception:
        pass
    # Minimal stdlib fallback: extract id fields from top-level declarations.
    return [{"id": pid} for pid in re.findall(r"""(?m)^\s{4}id\s*:\s*['"]([a-z0-9-]+)['"]""", raw)]


def _read_js_json_object(js_path: Path, global_name: str) -> Dict[str, Any]:
    if not js_path.exists():
        return {}
    raw = js_path.read_text(encoding="utf-8")
    m = re.search(rf"window\.{re.escape(global_name)}\s*=\s*(\{{[\s\S]*\}})\s*;?\s*$", raw)
    if not m:
        return {}
    parsed = json.loads(m.group(1))
    return parsed if isinstance(parsed, dict) else {}


def _read_png_dimensions(path: Path) -> Tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG header: {path}")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def check_docs_linkage(metadata: Dict[str, Any], docs_site_dir: Path = DOCS_SITE_DIR) -> Dict[str, Any]:
    """Verify docs/site pages, routes, anchors, screenshots, and asset-dims consistency."""
    errors: List[str] = []
    warnings: List[str] = []

    if not docs_site_dir.exists():
        return {"ok": False, "errors": [f"docs/site missing: {docs_site_dir}"], "warnings": warnings, "stats": {}}

    data_liber = _read_js_json_array(docs_site_dir / "data-liber.js", "DOCS_LIBER")
    data_official = _read_js_json_array(docs_site_dir / "data-official.js", "DOCS_OFFICIAL")
    data_custom = _read_js_json_array(docs_site_dir / "data-custom.js", "DOCS_CUSTOM")
    data_guides = _read_js_json_array(docs_site_dir / "data-guides.js", "DOCS_GUIDES")
    asset_dims = _read_js_json_object(docs_site_dir / "asset-dims.js", "ASSET_DIMS")

    all_pages = [*data_guides, *data_official, *data_custom, *data_liber]
    page_ids = {str(p.get("id", "")) for p in all_pages if p.get("id")}
    liber_widget_ids = {
        str(w.get("id", ""))
        for p in data_liber
        for w in (p.get("widgets") or [])
        if w.get("id")
    }

    # Check every entry's legacy route / screenshot / liber anchor
    for eid, rec in metadata.get("entries", {}).items():
        origin = rec.get("origin")
        doc_page_id = str(rec.get("docPageId", ""))
        if origin != "official":
            if doc_page_id and doc_page_id not in page_ids:
                errors.append(f"entry {eid}: missing docs pageId '{doc_page_id}'")
            if eid not in liber_widget_ids:
                errors.append(f"entry {eid}: missing anchor in data-liber.js")
        else:
            if doc_page_id and doc_page_id not in page_ids:
                errors.append(f"official entry {eid}: mapped docPageId '{doc_page_id}' not found in data-*.js")

        shot = str(rec.get("screenshot", "")).strip()
        if shot:
            shot_path = docs_site_dir / shot
            if not shot_path.exists():
                errors.append(f"entry {eid}: missing screenshot '{shot}'")
            else:
                try:
                    w, h = _read_png_dimensions(shot_path)
                    if shot not in asset_dims:
                        errors.append(f"entry {eid}: screenshot '{shot}' missing in asset-dims.js")
                    elif list(asset_dims[shot]) != [w, h]:
                        errors.append(
                            f"entry {eid}: screenshot dims mismatch for '{shot}' (disk={[w, h]}, asset-dims={asset_dims[shot]})"
                        )
                except ValueError as exc:
                    errors.append(f"entry {eid}: invalid PNG '{shot}': {exc}")

    # Check static HTML pages and sitemap.xml if present
    pages_dir = docs_site_dir / "pages"
    missing_html = []
    if pages_dir.exists():
        for pid in sorted(page_ids):
            if not (pages_dir / f"{pid}.html").exists():
                missing_html.append(pid)
        if missing_html:
            errors.append(f"missing static HTML pages: {missing_html[:10]}")

    sitemap_path = docs_site_dir / "sitemap.xml"
    sitemap_urls = 0
    if sitemap_path.exists():
        sitemap_text = sitemap_path.read_text(encoding="utf-8")
        sitemap_urls = sitemap_text.count("<loc>")
        for pid in sorted(page_ids):
            if f"/pages/{pid}.html" not in sitemap_text:
                warnings.append(f"sitemap.xml missing URL for page '{pid}'")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "pageCount": len(page_ids),
            "liberWidgetCount": len(liber_widget_ids),
            "assetDimsCount": len(asset_dims),
            "sitemapUrls": sitemap_urls,
        },
    }


def _module_exists(mod: str, repo_root: Path) -> bool:
    rel = Path(*mod.split("."))
    return (repo_root / rel.with_suffix(".py")).exists() or (repo_root / rel / "__init__.py").exists()


def check_api_exports(metadata: Dict[str, Any], *, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Check catalog entry module paths exist on disk and code snippets parse as valid Python."""
    errors: List[str] = []
    warnings: List[str] = []
    checked_modules = 0
    checked_snippets = 0

    raw_entries = {str(e["id"]): e for e in ALL_ENTRIES}

    for eid, rec in metadata.get("entries", {}).items():
        mod = str(rec.get("module", "")).strip()
        resolved = _VERIFIED_MODULE_PATHS.get(eid)
        if resolved is not None:
            for rmod in resolved:
                checked_modules += 1
                if not _module_exists(rmod, repo_root):
                    errors.append(f"entry {eid}: resolved module path not found for '{rmod}'")
            if mod and mod != resolved[0] and not _module_exists(mod, repo_root):
                warnings.append(f"entry {eid}: catalog.py module label '{mod}' mapped to {list(resolved)}")
        elif mod.startswith("qfluentwidgets"):
            checked_modules += 1
            if not _module_exists(mod, repo_root):
                errors.append(f"entry {eid}: module path not found for '{mod}'")

        entry_obj = raw_entries.get(eid)
        if entry_obj is not None:
            code = str(entry_obj.get("code", "")).strip()
            if code:
                checked_snippets += 1
                try:
                    ast.parse(code, filename=f"<catalog:{eid}>")
                except SyntaxError as exc:
                    errors.append(f"entry {eid}: code syntax error: {exc.msg} (line {exc.lineno})")
            else:
                errors.append(f"entry {eid}: missing example code")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "checkedModules": checked_modules,
            "checkedSnippets": checked_snippets,
        },
    }


def validate_metadata(
    metadata: Optional[Dict[str, Any]] = None,
    *,
    check_docs: bool = True,
    check_api: bool = True,
    repo_root: Path = REPO_ROOT,
    docs_site_dir: Path = DOCS_SITE_DIR,
) -> Dict[str, Any]:
    """Validate versioned metadata schema, uniqueness, origins, types, docs, and API links."""
    meta = metadata if metadata is not None else build_versioned_metadata(repo_root=repo_root)
    errors: List[str] = []
    warnings: List[str] = []

    if not meta.get("schemaVersion"):
        errors.append("missing schemaVersion")
    if not meta.get("packageVersion"):
        errors.append("missing packageVersion")

    # Version consistency check (_version.py / setup.py / __init__.py)
    versions = meta.get("versions") or {}
    if versions.get("setup_py") and versions.get("init_py") and versions["setup_py"] != versions["init_py"]:
        errors.append(
            f"version mismatch: setup.py={versions['setup_py']} != __init__.py={versions['init_py']}"
        )
    if versions.get("version_py"):
        for src_key in ("setup_py", "init_py"):
            if versions.get(src_key) and versions[src_key] != versions["version_py"]:
                errors.append(
                    f"version mismatch: {src_key}={versions[src_key]} != _version.py={versions['version_py']}"
                )

    # Validate functional types
    types = meta.get("functionalTypes") or []
    type_ids = set()
    for t in types:
        tid = str(t.get("id", "")).strip()
        if not tid or not re.match(r"^[a-z0-9-]+$", tid):
            errors.append(f"invalid typeId format: {tid!r}")
        if tid in type_ids:
            errors.append(f"duplicate typeId: {tid}")
        type_ids.add(tid)

    # Validate entries
    entries = meta.get("entries") or {}
    if not entries:
        errors.append("entries map is empty")

    for eid, rec in entries.items():
        if not re.match(r"^[a-z0-9-]+$", str(eid)):
            errors.append(f"invalid entryId format (must be stable ASCII slug): {eid!r}")
        if rec.get("entryId") != eid:
            errors.append(f"entry {eid}: mismatched record entryId {rec.get('entryId')!r}")
        origin = rec.get("origin")
        if origin not in VALID_ORIGINS:
            errors.append(f"entry {eid}: invalid origin {origin!r}")
        tid = rec.get("typeId")
        if tid not in type_ids:
            errors.append(f"entry {eid}: unmapped or invalid typeId {tid!r}")
        kind = rec.get("kind")
        if kind not in VALID_KINDS:
            errors.append(f"entry {eid}: invalid kind {kind!r}")
        if not rec.get("previewFactory"):
            errors.append(f"entry {eid}: missing previewFactory")
        if not rec.get("hasCode"):
            errors.append(f"entry {eid}: missing code snippet")

    # Validate navItems uniqueness & reachability
    seen_item_ids = set()
    nav_items = meta.get("navItems") or []
    for item in nav_items:
        iid = str(item.get("itemId", "")).strip()
        eid = str(item.get("entryId", "")).strip()
        tid = str(item.get("typeId", "")).strip()
        if not iid or not re.match(r"^[a-z0-9-/]+$", iid):
            errors.append(f"invalid itemId format: {iid!r}")
        if iid in seen_item_ids:
            errors.append(f"duplicate itemId: {iid}")
        seen_item_ids.add(iid)
        if eid not in entries:
            errors.append(f"navItem {iid}: orphan entryId '{eid}'")
        if tid not in type_ids:
            errors.append(f"navItem {iid}: invalid typeId '{tid}'")
        if item.get("origin") not in VALID_ORIGINS:
            errors.append(f"navItem {iid}: invalid origin {item.get('origin')!r}")

    docs_report = check_docs_linkage(meta, docs_site_dir=docs_site_dir) if check_docs else None
    if docs_report is not None:
        errors.extend(docs_report["errors"])
        warnings.extend(docs_report["warnings"])

    api_report = check_api_exports(meta, repo_root=repo_root) if check_api else None
    if api_report is not None:
        errors.extend(api_report["errors"])
        warnings.extend(api_report["warnings"])

    return {
        "ok": len(errors) == 0,
        "schemaVersion": meta.get("schemaVersion"),
        "packageVersion": meta.get("packageVersion"),
        "gitCommit": meta.get("gitCommit"),
        "entryCount": len(entries),
        "navItemCount": len(nav_items),
        "functionalTypeCount": len(type_ids),
        "originCounts": meta.get("originCounts", {}),
        "errors": errors,
        "warnings": warnings,
        "docs": docs_report,
        "api": api_report,
    }


def export_metadata_json(output_path: Path, *, repo_root: Path = REPO_ROOT) -> Path:
    """Write deterministic JSON snapshot of the versioned metadata."""
    meta = build_versioned_metadata(repo_root=repo_root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return output_path
