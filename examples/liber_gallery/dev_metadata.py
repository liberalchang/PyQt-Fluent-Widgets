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
DEFAULT_API_MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"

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

# Verified real module paths for multi-module entries (and historical audit map).
VERIFIED_MODULE_PATHS: Dict[str, Tuple[str, ...]] = {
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
_VERIFIED_MODULE_PATHS = VERIFIED_MODULE_PATHS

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


def _parse_import_specs(import_stmt: str) -> List[Tuple[str, str]]:
    """Parse ``from pkg.mod import A, B as C`` clauses into ``(module, symbol)`` pairs."""
    specs: List[Tuple[str, str]] = []
    for part in str(import_stmt).split(";"):
        stmt = part.strip()
        if not stmt:
            continue
        m = re.match(r"from\s+([\w.]+)\s+import\s+(.+)", stmt)
        if not m:
            continue
        mod = m.group(1).strip()
        for item in m.group(2).split(","):
            name = item.strip().strip("()")
            if " as " in name:
                name = name.split(" as ", 1)[0].strip()
            if name and name != "*" and re.match(r"^[A-Za-z_]\w*$", name):
                specs.append((mod, name))
    return specs


def _extract_symbols_from_import(import_stmt: str) -> List[str]:
    """Parse explicit imported symbol names from an ``importPath`` string."""
    return [sym for _mod, sym in _parse_import_specs(import_stmt)]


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

        mod_str = str(entry.get("module", "")).strip()
        related_mods = list(_VERIFIED_MODULE_PATHS.get(eid, (mod_str,) if mod_str else ()))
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
            "module": mod_str,
            "relatedModules": related_mods,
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


def _resolve_module_file(mod: str, repo_root: Path) -> Optional[Path]:
    rel = Path(*mod.split("."))
    py_file = repo_root / rel.with_suffix(".py")
    if py_file.is_file():
        return py_file
    init_file = repo_root / rel / "__init__.py"
    if init_file.is_file():
        return init_file
    return None


def _module_exists(mod: str, repo_root: Path) -> bool:
    return _resolve_module_file(mod, repo_root) is not None


def _resolve_relative_module(current_mod: str, is_pkg: bool, level: int, target_mod: Optional[str]) -> str:
    parts = current_mod.split(".")
    base_parts = parts if is_pkg else parts[:-1]
    trim = max(0, level - 1)
    if trim > 0:
        base_parts = base_parts[:-trim] if trim <= len(base_parts) else []
    if target_mod:
        return ".".join([*base_parts, *target_mod.split(".")]) if base_parts else target_mod
    return ".".join(base_parts)


def _module_exports_symbol_ast(
    mod: str,
    symbol: str,
    repo_root: Path,
    _visited: Optional[set] = None,
) -> bool:
    """Statically verify via AST whether ``mod`` defines or re-exports ``symbol``."""
    visited = _visited if _visited is not None else set()
    if mod in visited:
        return False
    visited.add(mod)

    file_path = _resolve_module_file(mod, repo_root)
    if file_path is None:
        return False
    is_pkg = file_path.name == "__init__.py"
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    except (OSError, SyntaxError):
        return False

    star_targets: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == symbol:
            return True
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == symbol:
                    return True
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == symbol:
            return True
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                exported = alias.asname or alias.name
                if exported == symbol:
                    return True
                if alias.name == "*":
                    if node.level > 0:
                        rel_mod = _resolve_relative_module(mod, is_pkg, node.level, node.module)
                        if rel_mod:
                            star_targets.append(rel_mod)
                    elif node.module and node.module.startswith(("qfluentwidgets", "examples")):
                        star_targets.append(node.module)

    for star_mod in star_targets:
        if _module_exports_symbol_ast(star_mod, symbol, repo_root, visited):
            return True
    return False


def _modules_align(catalog_modules: Sequence[str], manifest_module: str) -> bool:
    """Return True if manifest_module matches or lives under any catalog module prefix."""
    if not manifest_module:
        return False
    if manifest_module == "qfluentwidgets":
        return True
    for cmod in catalog_modules:
        if not cmod:
            continue
        if manifest_module == cmod or manifest_module.startswith(f"{cmod}.") or cmod.startswith(f"{manifest_module}."):
            return True
    return False


def compare_api_with_manifest(
    metadata: Optional[Dict[str, Any]] = None,
    *,
    manifest_path: Path = DEFAULT_API_MANIFEST_PATH,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Compare pure-Python metadata exports against M12 ``m12_public_api_manifest.json``.

    Checks ``name``, ``module``, ``attribute``, ``kind``, ``stability``, ``optional``
    and ``signature`` fields from the manifest without importing Qt/NumPy/Vispy.
    """
    meta = metadata if metadata is not None else build_versioned_metadata(repo_root=repo_root)
    errors: List[str] = []
    warnings: List[str] = []
    confirmed_items: List[Dict[str, Any]] = []
    matched_top: List[Dict[str, Any]] = []
    subpackage_exports: List[Dict[str, Any]] = []
    demo_entries: List[Dict[str, Any]] = []

    if not manifest_path.is_file():
        return {
            "ok": False,
            "manifestPath": str(manifest_path),
            "manifestSchemaVersion": None,
            "manifestPackageVersion": None,
            "metadataPackageVersion": meta.get("packageVersion"),
            "versionMatches": False,
            "summary": {
                "topLevelManifestCount": 0,
                "stabilityCounts": {},
                "checkedTopLevelImports": 0,
                "checkedSubpackageImports": 0,
                "demoEntryCount": 0,
                "diffCount": 1,
                "confirmedItemCount": 0,
                "errorCount": 1,
                "warningCount": 0,
            },
            "matchedTopLevel": [],
            "subpackageExports": [],
            "demoEntries": [],
            "confirmedItems": [],
            "manualReviewNotes": [],
            "errors": [f"API manifest not found: {manifest_path}"],
            "warnings": [],
        }

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    top_level: Dict[str, Dict[str, Any]] = manifest.get("topLevel") or {}
    manifest_ver = manifest.get("packageVersion")
    meta_ver = meta.get("packageVersion")
    version_matches = bool(manifest_ver) and manifest_ver == meta_ver
    if not version_matches:
        errors.append(
            f"API manifest version mismatch: manifest={manifest_ver} != metadata={meta_ver}"
        )

    for eid, rec in sorted((meta.get("entries") or {}).items()):
        imp = str(rec.get("importPath", "")).strip()
        pairs = _parse_import_specs(imp)
        if not pairs:
            warnings.append(f"entry {eid}: no parseable importPath symbols ({imp!r})")
            continue

        catalog_mods = list(rec.get("relatedModules") or [])
        if rec.get("module") and rec["module"] not in catalog_mods:
            catalog_mods.insert(0, str(rec["module"]))
        extra_dep = str(rec.get("extraDep", "")).strip()

        for imp_mod, sym in pairs:
            if imp_mod == "qfluentwidgets":
                m_entry = top_level.get(sym)
                if m_entry is None:
                    errors.append(f"entry {eid}: symbol '{sym}' imported from 'qfluentwidgets' is missing in M12 manifest")
                    continue

                required_fields = ("name", "module", "attribute", "kind", "stability", "optional")
                missing_fields = [f for f in required_fields if f not in m_entry]
                if missing_fields:
                    errors.append(f"entry {eid}: manifest entry '{sym}' missing fields {missing_fields}")
                    continue

                manifest_mod = str(m_entry["module"])
                aligned = _modules_align(catalog_mods, manifest_mod)
                row = {
                    "entryId": eid,
                    "name": m_entry["name"],
                    "importModule": imp_mod,
                    "manifestModule": manifest_mod,
                    "attribute": m_entry["attribute"],
                    "kind": m_entry["kind"],
                    "stability": m_entry["stability"],
                    "optional": m_entry["optional"],
                    "signature": m_entry.get("signature"),
                    "catalogModules": catalog_mods,
                    "extraDep": extra_dep,
                    "moduleAligned": aligned,
                }
                matched_top.append(row)

                if not aligned:
                    confirmed_items.append(
                        {
                            "category": "module_reexport_note",
                            "entryId": eid,
                            "symbol": sym,
                            "detail": f"manifest module '{manifest_mod}' differs from catalog modules {catalog_mods} (re-exported via package namespace)",
                        }
                    )

                if m_entry["stability"] in ("legacy_review", "compat_alias"):
                    confirmed_items.append(
                        {
                            "category": f"stability_{m_entry['stability']}",
                            "entryId": eid,
                            "symbol": sym,
                            "detail": f"manifest classifies '{sym}' as {m_entry['stability']}",
                        }
                    )

                if m_entry["optional"] is not None and not extra_dep:
                    confirmed_items.append(
                        {
                            "category": "optional_dep_note",
                            "entryId": eid,
                            "symbol": sym,
                            "detail": f"manifest marks '{sym}' optional='{m_entry['optional']}' while catalog extraDep is empty",
                        }
                    )
            elif imp_mod.startswith("qfluentwidgets."):
                mod_exists = _module_exists(imp_mod, repo_root)
                sym_found = _module_exports_symbol_ast(imp_mod, sym, repo_root) if mod_exists else False
                subpackage_exports.append(
                    {
                        "entryId": eid,
                        "importModule": imp_mod,
                        "name": sym,
                        "inTopLevelManifest": sym in top_level,
                        "moduleExists": mod_exists,
                        "symbolFoundInAst": sym_found,
                        "status": "confirmed_subpackage" if (mod_exists and sym_found) else "missing",
                    }
                )
                if not mod_exists:
                    errors.append(f"entry {eid}: subpackage module '{imp_mod}' not found on disk")
                elif not sym_found:
                    errors.append(f"entry {eid}: symbol '{sym}' not found via AST in '{imp_mod}'")
                else:
                    confirmed_items.append(
                        {
                            "category": "subpackage_export",
                            "entryId": eid,
                            "symbol": f"{imp_mod}.{sym}",
                            "detail": "intentional subpackage export (not part of top-level __all__ manifest)",
                        }
                    )
            else:
                mod_exists = _module_exists(imp_mod, repo_root)
                demo_entries.append(
                    {
                        "entryId": eid,
                        "importModule": imp_mod,
                        "name": sym,
                        "moduleExists": mod_exists,
                    }
                )
                if not mod_exists:
                    errors.append(f"entry {eid}: demo module '{imp_mod}' not found on disk")

    for finding in manifest.get("knownExportFindings") or []:
        confirmed_items.append(
            {
                "category": "manifest_known_finding",
                "entryId": "*",
                "symbol": str(finding.get("symbol", "")),
                "detail": f"{finding.get('issue', '')}: {finding.get('detail', '')}".strip(),
            }
        )

    manual_review_notes = [
        "Python overloads, dynamic kwargs forwarding, and Qt Signal(...) declarations cannot be fully verified by static JSON/AST comparison and remain manually curated in catalog.py.",
        "Signature text in catalog.py is concise documentation form; authoritative runtime inspect.signature values are recorded in tests/fixtures/m12_public_api_manifest.json.",
    ]

    summary = {
        "topLevelManifestCount": len(top_level),
        "stabilityCounts": dict((manifest.get("summary") or {}).get("stabilityCounts") or {}),
        "checkedTopLevelImports": len(matched_top),
        "checkedSubpackageImports": len(subpackage_exports),
        "demoEntryCount": len(demo_entries),
        "diffCount": len(errors),
        "confirmedItemCount": len(confirmed_items),
        "errorCount": len(errors),
        "warningCount": len(warnings),
    }

    return {
        "ok": len(errors) == 0,
        "manifestPath": str(manifest_path),
        "manifestSchemaVersion": manifest.get("schemaVersion"),
        "manifestPackageVersion": manifest_ver,
        "metadataPackageVersion": meta_ver,
        "versionMatches": version_matches,
        "summary": summary,
        "matchedTopLevel": matched_top,
        "subpackageExports": subpackage_exports,
        "demoEntries": demo_entries,
        "confirmedItems": confirmed_items,
        "manualReviewNotes": manual_review_notes,
        "errors": errors,
        "warnings": warnings,
    }


def format_api_diff_markdown(report: Dict[str, Any]) -> str:
    """Format an API diff report dict as readable Markdown."""
    s = report.get("summary") or {}
    lines = [
        f"# API 差异报告（{'0 差异 / 通过' if report.get('ok') else '存在差异 / 失败'}）",
        "",
        f"- Manifest 版本：`{report.get('manifestPackageVersion')}`（schema `{report.get('manifestSchemaVersion')}`）",
        f"- Metadata 版本：`{report.get('metadataPackageVersion')}`（对齐：`{report.get('versionMatches')}`）",
        f"- 顶层 Manifest 符号数：{s.get('topLevelManifestCount', 0)}（稳定性分布：`{s.get('stabilityCounts', {})}`）",
        f"- 已比对顶层导入：{s.get('checkedTopLevelImports', 0)}",
        f"- 已核验子包导出：{s.get('checkedSubpackageImports', 0)}",
        f"- 演示入口模块：{s.get('demoEntryCount', 0)}",
        f"- 未豁免差异数（errors）：{s.get('diffCount', 0)}",
        f"- 已确认说明/豁免项：{s.get('confirmedItemCount', 0)}",
    ]
    if report.get("errors"):
        lines.extend(["", "## 未豁免差异（错误）", *[f"- {e}" for e in report["errors"]]])
    if report.get("warnings"):
        lines.extend(["", "## 警告", *[f"- {w}" for w in report["warnings"]]])
    if report.get("confirmedItems"):
        lines.extend(["", "## 已确认项 / 豁免清单"])
        for item in report["confirmedItems"]:
            lines.append(
                f"- `[{item.get('category')}]` `{item.get('entryId')}` / `{item.get('symbol')}`：{item.get('detail')}"
            )
    if report.get("manualReviewNotes"):
        lines.extend(["", "## 人工校订说明", *[f"- {n}" for n in report["manualReviewNotes"]]])
    return "\n".join(lines) + "\n"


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
    check_api_manifest: Optional[bool] = None,
    check_runtime_catalog: bool = False,
    manifest_path: Optional[Path] = None,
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

    run_manifest_check = check_api if check_api_manifest is None else check_api_manifest
    resolved_manifest = manifest_path or (repo_root / "tests" / "fixtures" / "m12_public_api_manifest.json")
    api_diff_report = (
        compare_api_with_manifest(meta, manifest_path=resolved_manifest, repo_root=repo_root)
        if run_manifest_check
        else None
    )
    if api_diff_report is not None:
        errors.extend(api_diff_report["errors"])
        warnings.extend(api_diff_report["warnings"])

    runtime_catalog_report = (
        validate_runtime_catalog_map(
            build_runtime_catalog_map(metadata=meta, repo_root=repo_root, docs_site_dir=docs_site_dir),
            manifest_path=resolved_manifest,
            repo_root=repo_root,
            docs_site_dir=docs_site_dir,
        )
        if check_runtime_catalog
        else None
    )
    if runtime_catalog_report is not None:
        errors.extend(runtime_catalog_report["errors"])
        warnings.extend(runtime_catalog_report["warnings"])

    result: Dict[str, Any] = {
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
        "apiDiff": api_diff_report,
    }
    if runtime_catalog_report is not None:
        result["runtimeCatalog"] = runtime_catalog_report
    return result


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


# ---------------------------------------------------------------------------
# M21 Unified 294-item Runtime Catalog & Documentation Mapping (pure Python)
# ---------------------------------------------------------------------------
_ENTRY_EXTRA_DOC_PAGES: Dict[str, Tuple[str, ...]] = {
    "command-bar": ("command-bar",),
    "command-bar-variants": ("command-bar",),
    "color-pickers": ("color-pickers",),
    "menu-bar": ("menu-bar",),
    "tool-panel": ("tool-panel",),
    "drawer-window": ("drawer-window",),
    "hybrid-window": ("hybrid-window",),
    "top-navigation-bar": ("top-navigation",),
    "top-navigation-window": ("top-navigation",),
    "fluent-splitter": ("splitter",),
    "echarts-chart": ("echarts",),
    "extra-icons": ("extra-icons",),
    "vispy-2d-3d-drawing": ("vispy",),
    "chat-native": ("chat-native",),
    "chat-streaming-web": ("chat-streaming",),
    "official-basic-input": ("selection", "sliders", "combos"),
    "official-icons": ("icon",),
    "official-status-info": ("progress",),
    "official-navigation": ("tabs-scroll",),
}

_ITEM_EXTRA_DOC_PAGES: Dict[str, Tuple[str, ...]] = {
    "official-supplement/model-combo-box": ("combos",),
    "official-supplement/plain-text-edit": ("text-inputs",),
    "official-supplement/acrylic-line-edit": ("text-inputs", "material-media"),
    "official-supplement/acrylic-combo-box": ("combos", "material-media"),
    "official-supplement/adaptive-flow-layout": ("cards-layout",),
    "official-supplement/transition-stacked-widget": ("tabs-scroll",),
    "official-supplement/navigation-interface": ("navigation-widgets",),
    "official-supplement/navigation-panel": ("navigation-widgets",),
    "official-supplement/dot-info-badge": ("feedback",),
    "official-supplement/icon-info-badge": ("feedback",),
    "official-supplement/folder-list-dialog": ("dialogs",),
    "official-supplement/system-tray-menu": ("flyout-menu",),
    "official-supplement/acrylic-menu": ("flyout-menu", "material-media"),
    "official-supplement/text-browser": ("labels-icons",),
}

_ENTRY_TEST_MODULES: Dict[str, Tuple[str, ...]] = {
    # ---- custom & enhanced (36 parent entries) ----
    "number-box": ("tests/test_m3_status_input.py", "tests/test_m4_data_form.py", "tests/test_m17_dev.py", "tests/test_m12_widgets.py"),
    "unit-spin-box": ("tests/test_m3_status_input.py", "tests/test_m4_data_form.py", "tests/test_m17_dev.py"),
    "path-picker": ("tests/test_m3_status_input.py", "tests/test_m4_data_form.py", "tests/test_m17_dev.py"),
    "chat-input": ("tests/test_m8_ai_assistant.py", "tests/test_m16_ai.py"),
    "file-manager-page": ("tests/test_m14_data.py", "tests/test_m11_perf.py", "tests/test_m9_doc_gaps.py", "tests/test_gallery_custom_targets.py"),
    "sortable-table": ("tests/test_sortable_table.py", "tests/test_m1_stability.py", "tests/test_p2_data_and_pro_material.py"),
    "fluent-data-grid": ("tests/test_m4_data_form.py", "tests/test_m14_data.py", "tests/test_m12_widgets.py", "tests/test_m17_dev.py"),
    "property-grid": ("tests/test_m4_data_form.py", "tests/test_m14_data.py", "tests/test_m17_dev.py"),
    "fluent-form": ("tests/test_m4_data_form.py", "tests/test_m14_data.py", "tests/test_m17_dev.py"),
    "top-navigation-bar": ("tests/test_top_navigation.py", "tests/test_top_navigation_simple.py", "tests/test_m2_design_tokens.py"),
    "command-bar": ("tests/test_m6_command_system.py", "tests/test_command_bar_advanced.py", "tests/test_command_bar_orientation.py"),
    "command-palette": ("tests/test_m6_command_system.py", "tests/test_m14_dock.py", "tests/test_m9_doc_gaps.py"),
    "adaptive-layout": ("tests/test_m5_professional_layout.py", "tests/test_m12_widgets.py", "tests/test_m12_public_api.py", "tests/test_gallery_custom_targets.py"),
    "list-details-view": ("tests/test_m5_professional_layout.py",),
    "fluent-dock-widget": ("tests/test_m5_professional_layout.py", "tests/test_m14_dock.py", "tests/test_p2_data_and_pro_material.py"),
    "state-feedback": ("tests/test_m3_status_input.py", "tests/test_m4_data_form.py", "tests/test_gallery_custom_targets.py"),
    "status-indicators": ("tests/test_m3_status_input.py", "tests/test_m4_data_form.py", "tests/test_m17_dev.py", "tests/test_gallery_custom_targets.py"),
    "scene-viewer-page": ("tests/test_m15_stream.py", "tests/test_m15_pick.py", "tests/test_m15_project.py", "tests/test_m9_doc_gaps.py"),
    "scene-property-panel": ("tests/test_m9_doc_gaps.py", "tests/test_m7_engineering_visualization.py"),
    "scene-overlays-measure": ("tests/test_m7_engineering_visualization.py", "tests/test_m12_public_api.py"),
    "echarts-chart": ("tests/test_m17_dev.py", "tests/test_m1_stability.py", "tests/test_m9_doc_gaps.py", "tests/test_p2_data_and_pro_material.py"),
    "assistant-panel": ("tests/test_m8_ai_assistant.py", "tests/test_m16_ai.py", "tests/test_m17_dev.py"),
    "ai-cards-diff": ("tests/test_m8_ai_assistant.py", "tests/test_gallery_custom_targets.py", "tests/test_m9_doc_gaps.py"),
    "enhanced-inputs": ("tests/test_tooltip_slider.py", "tests/test_tooltip_follow.py", "tests/test_gallery_custom_targets.py"),
    "color-pickers": ("tests/test_color_pickers.py", "tests/test_gallery_custom_targets.py"),
    "top-navigation-window": ("tests/test_top_navigation_window.py", "tests/test_navigation.py", "tests/test_gallery_theme_and_material_styles.py"),
    "menu-bar": ("tests/test_menu_bar.py", "tests/test_m19_menu_batch.py"),
    "command-bar-variants": ("tests/test_command_bar_advanced.py", "tests/test_command_bar_orientation.py", "tests/test_command_bar_views.py"),
    "tool-panel": ("tests/test_tool_panel.py", "tests/test_tool_panel_views.py", "tests/test_tool_panel_with_text.py", "tests/test_gallery_custom_targets.py"),
    "drawer-window": ("tests/test_gallery_dark_and_hybrid_fixes.py", "tests/test_window_material_acceptance.py", "tests/test_gallery_custom_targets.py"),
    "hybrid-window": ("tests/test_qml_splash.py", "tests/test_gallery_dark_and_hybrid_fixes.py", "tests/test_m9_doc_gaps.py", "tests/test_m10_release.py"),
    "fluent-splitter": ("tests/test_splitter.py", "tests/test_drag_only_splitter_complete.py"),
    "extra-icons": ("tests/test_presets_icons.py", "tests/test_gallery_custom_targets.py"),
    "vispy-2d-3d-drawing": ("tests/test_vispy_widget.py", "tests/test_drawing_view.py", "tests/test_drawingview_gallery_integration.py"),
    "chat-streaming-web": ("tests/test_streaming_chat.py", "tests/test_m16_webengine.py", "tests/test_m16_ai.py", "tests/test_m8_ai_assistant.py"),
    "chat-native": ("tests/test_chat_dialog.py", "tests/test_m8_ai_assistant.py", "tests/test_gallery_custom_targets.py"),
    # ---- official (17 parent entries) ----
    "official-basic-input": ("tests/test_gallery_official_targets.py", "tests/test_controls_inputs_selection_buttons.py", "tests/test_controls_inputs_combos_editors_settings.py", "tests/test_m20_inputs.py", "tests/test_m20_combos_tabs.py"),
    "official-date-time": ("tests/test_gallery_official_targets.py", "tests/test_controls_inputs_combos_editors_settings.py"),
    "official-dialogs": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_dialogs_nav_windows.py", "tests/test_m20_feedback.py"),
    "official-icons": ("tests/test_gallery_official_targets.py", "tests/test_presets_icons.py"),
    "official-layout": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_data_containers.py"),
    "official-material": ("tests/test_gallery_official_targets.py", "tests/test_material_surface.py", "tests/test_controls_media_image.py"),
    "official-menus": ("tests/test_gallery_official_targets.py", "tests/test_m19_menu_batch.py", "tests/test_controls_views_dialogs_nav_windows.py"),
    "official-navigation": ("tests/test_gallery_official_targets.py", "tests/test_navigation.py", "tests/test_controls_views_dialogs_nav_windows.py", "tests/test_controls_views_tabs_filters.py", "tests/test_m20_combos_tabs.py"),
    "official-scroll": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_tabs_filters.py"),
    "official-status-info": ("tests/test_gallery_official_targets.py", "tests/test_controls_feedback_core.py", "tests/test_controls_feedback_extra.py", "tests/test_m20_feedback.py"),
    "official-text": ("tests/test_gallery_official_targets.py", "tests/test_controls_inputs_combos_editors_settings.py", "tests/test_m20_inputs.py"),
    "official-view": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_data_containers.py"),
    "official-windows": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_dialogs_nav_windows.py", "tests/test_native_frame_theme.py"),
    "official-settings": ("tests/test_gallery_official_targets.py", "tests/test_controls_inputs_combos_editors_settings.py"),
    "official-media": ("tests/test_gallery_official_targets.py", "tests/test_controls_media_views.py", "tests/test_controls_media_p1.py", "tests/test_m20_media.py"),
    "official-labels-avatars": ("tests/test_gallery_official_targets.py", "tests/test_controls_media_image.py", "tests/test_m20_feedback.py"),
    "official-supplement": ("tests/test_gallery_official_targets.py", "tests/test_controls_views_data_containers.py", "tests/test_controls_feedback_extra.py", "tests/test_material_surface.py"),
}

_PREVIEW_ERROR_FALLBACK_TITLES: Tuple[str, ...] = (
    "预览加载失败",
    "未注册控件目标",
    "未注册预览",
    "未找到官方控件示例",
    "预览不可用",
)

_PREVIEW_DEGRADED_FALLBACK_TITLES: Tuple[str, ...] = (
    "缺少可选依赖",
    "缺少三维可视化依赖",
    "图表依赖不可用",
    "未检测到 QtWebEngine（PySide6-Addons）",
    "多媒体依赖不可用",
)


def _to_repo_rel_posix(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _resolve_item_docs_pages(
    entry_id: str,
    item_id: str,
    origin: str,
    primary_doc_page_id: str,
    *,
    repo_root: Path,
    docs_site_dir: Path,
) -> List[str]:
    """Return ordered deduplicated repo-relative docs/site/pages/*.html paths."""
    page_ids: List[str] = []
    if primary_doc_page_id:
        page_ids.append(primary_doc_page_id)
    for pid in _ENTRY_EXTRA_DOC_PAGES.get(entry_id, ()):
        if pid not in page_ids:
            page_ids.append(pid)
    for pid in _ITEM_EXTRA_DOC_PAGES.get(item_id, ()):
        if pid not in page_ids:
            page_ids.append(pid)

    pages_dir = docs_site_dir / "pages"
    out: List[str] = []
    for pid in page_ids:
        html_path = pages_dir / f"{pid}.html"
        if html_path.is_file():
            out.append(_to_repo_rel_posix(html_path, repo_root))
        else:
            out.append(f"docs/site/pages/{pid}.html")
    return out


def _resolve_item_test_modules(entry_id: str, origin: str) -> List[str]:
    """Return ordered deduplicated repo-relative test module paths covering an item."""
    mods: List[str] = list(_ENTRY_TEST_MODULES.get(entry_id, ()))
    base_suite = (
        "tests/test_gallery_official_targets.py"
        if origin == "official"
        else "tests/test_gallery_custom_targets.py"
    )
    if base_suite not in mods:
        mods.append(base_suite)
    return mods


def build_runtime_catalog_map(
    *,
    items: Optional[Sequence[Dict[str, Any]]] = None,
    entries: Optional[Sequence[Dict[str, Any]]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    repo_root: Path = REPO_ROOT,
    docs_site_dir: Path = DOCS_SITE_DIR,
) -> Dict[str, Any]:
    """Build the unified pure-Python mapping for all 294 runtime navigation items.

    Connects ``gallery_navigation.ITEMS`` (294 runtime control items) with
    ``catalog.ALL_ENTRIES`` (53 parent demos) and ``dev_metadata`` (69 dev-metadata
    records), including explicit parent route/demo file, import/public class info,
    docs/site HTML pages, covering test modules, and preview target metadata.
    """
    if items is None:
        from . import gallery_navigation

        src_items = list(gallery_navigation.ITEMS)
    else:
        src_items = list(items)

    src_entries = list(entries) if entries is not None else list(ALL_ENTRIES)
    entries_by_id = {str(e["id"]): e for e in src_entries}
    meta = metadata if metadata is not None else build_versioned_metadata(entries=src_entries, repo_root=repo_root)
    meta_entries = meta.get("entries") or {}
    dev_nav_ids = {str(n.get("itemId", "")) for n in (meta.get("navItems") or []) if n.get("itemId")}

    records: List[Dict[str, Any]] = []
    origin_counts = {"official": 0, "enhanced": 0, "custom": 0}

    for item in src_items:
        item_id = str(item.get("itemId", ""))
        parent_entry_id = str(item.get("entryId", item.get("id", "")))
        display_name = str(item.get("displayName", ""))
        kind = str(item.get("kind", "control"))
        origin = str(item.get("origin", ""))
        type_id = str(item.get("typeId", ""))
        target_key = str(item.get("targetKey", "") or "")
        snippet_key = str(item.get("snippetKey", "") or "")
        item_module = str(item.get("module", "")).strip()
        import_path = str(item.get("importPath", "")).strip()
        preview_factory = str(item.get("previewFactory", "")).strip()
        extra_dep = str(item.get("extraDep", "")).strip()

        if origin in origin_counts:
            origin_counts[origin] += 1

        parent_entry = entries_by_id.get(parent_entry_id)
        parent_meta = meta_entries.get(parent_entry_id) or {}
        parent_doc_page_id = str(parent_meta.get("docPageId", ""))
        parent_doc_anchor = str(parent_meta.get("docAnchor", parent_entry_id))

        parent_route_key = (
            f"{parent_doc_page_id}#{parent_doc_anchor}" if parent_doc_page_id else parent_entry_id
        )
        parent_demo_mod = str((parent_entry or {}).get("module", "")).strip()
        parent_demo_file = ""
        if parent_demo_mod:
            resolved_demo = _resolve_module_file(parent_demo_mod, repo_root)
            parent_demo_file = (
                _to_repo_rel_posix(resolved_demo, repo_root)
                if resolved_demo is not None
                else f"{parent_demo_mod.replace('.', '/')}.py"
            )

        import_specs = _parse_import_specs(import_path)
        public_classes = list(dict.fromkeys(sym for _mod, sym in import_specs))
        import_modules = list(dict.fromkeys(mod for mod, _sym in import_specs))
        if display_name in public_classes:
            public_class = display_name
        elif public_classes:
            public_class = public_classes[0]
        else:
            public_class = ""

        docs_pages = _resolve_item_docs_pages(
            parent_entry_id,
            item_id,
            origin,
            parent_doc_page_id,
            repo_root=repo_root,
            docs_site_dir=docs_site_dir,
        )
        test_modules = _resolve_item_test_modules(parent_entry_id, origin)

        if target_key:
            factory_module = (
                "examples.liber_gallery.official_targets"
                if origin == "official"
                else "examples.liber_gallery.custom_targets"
            )
            preview_mode = "split_target"
        else:
            factory_module = "examples.liber_gallery.previews"
            preview_mode = "parent_factory"

        records.append(
            {
                "itemId": item_id,
                "displayName": display_name,
                "kind": kind,
                "origin": origin,
                "typeId": type_id,
                "targetKey": target_key,
                "snippetKey": snippet_key,
                "parentEntryId": parent_entry_id,
                "parent": {
                    "entryId": parent_entry_id,
                    "displayName": str((parent_entry or {}).get("title", "")),
                    "routeKey": parent_route_key,
                    "demoFile": parent_demo_file,
                    "origin": str((parent_entry or {}).get("origin", "")),
                    "legacyCategoryId": str((parent_entry or {}).get("categoryId", "")),
                    "previewFactory": str((parent_entry or {}).get("previewFactory", "")),
                },
                "publicClass": public_class,
                "publicClasses": public_classes,
                "importPath": import_path,
                "module": item_module,
                "importModules": import_modules,
                "docsPages": docs_pages,
                "testModules": test_modules,
                "previewTarget": {
                    "mode": preview_mode,
                    "factoryModule": factory_module,
                    "previewFactory": preview_factory,
                    "targetKey": target_key,
                    "extraDep": extra_dep,
                    "hasExtraDep": bool(extra_dep),
                },
                "inDevMetadataEntries": parent_entry_id in meta_entries,
                "inDevMetadataNav": item_id in dev_nav_ids,
            }
        )

    return {
        "schemaVersion": meta.get("schemaVersion", METADATA_SCHEMA_VERSION),
        "packageVersion": meta.get("packageVersion"),
        "gitCommit": meta.get("gitCommit"),
        "totalItems": len(records),
        "parentEntryCount": len(entries_by_id),
        "devMetadataNavCount": len(dev_nav_ids),
        "originCounts": origin_counts,
        "items": records,
    }


def validate_runtime_catalog_map(
    runtime_map: Optional[Dict[str, Any]] = None,
    *,
    entries: Optional[Sequence[Dict[str, Any]]] = None,
    manifest_path: Optional[Path] = None,
    repo_root: Path = REPO_ROOT,
    docs_site_dir: Path = DOCS_SITE_DIR,
) -> Dict[str, Any]:
    """Validate completeness, parent/API/docs/test/preview linkage across all runtime items."""
    rmap = runtime_map if runtime_map is not None else build_runtime_catalog_map(
        entries=entries,
        repo_root=repo_root,
        docs_site_dir=docs_site_dir,
    )
    src_entries = list(entries) if entries is not None else list(ALL_ENTRIES)
    entries_by_id = {str(e["id"]): e for e in src_entries}

    errors: List[str] = []
    warnings: List[str] = []

    resolved_manifest = manifest_path or (repo_root / "tests" / "fixtures" / "m12_public_api_manifest.json")
    manifest_top: Optional[Dict[str, Any]] = None
    manifest_version: Optional[str] = None
    if resolved_manifest.is_file():
        manifest_data = json.loads(resolved_manifest.read_text(encoding="utf-8"))
        manifest_top = manifest_data.get("topLevel") or {}
        manifest_version = manifest_data.get("packageVersion")
    else:
        errors.append(f"API manifest not found: {resolved_manifest}")

    items = list(rmap.get("items") or [])
    if not items:
        errors.append("runtime catalog map is empty")

    seen_ids = set()
    covered_parents = set()
    unique_docs = set()
    unique_tests = set()
    parent_covered_count = 0
    docs_covered_count = 0
    test_covered_count = 0
    api_verified_count = 0
    dev_nav_matched_count = 0

    ast_cache: Dict[Tuple[str, str], bool] = {}

    for idx, rec in enumerate(items):
        iid = str(rec.get("itemId", "")).strip()
        label = iid or f"items[{idx}]"

        if not iid:
            errors.append(f"{label}: empty itemId")
        elif iid in seen_ids:
            errors.append(f"duplicate runtime itemId: {iid}")
        else:
            seen_ids.add(iid)

        if not str(rec.get("displayName", "")).strip():
            errors.append(f"{label}: empty displayName")
        if rec.get("origin") not in VALID_ORIGINS:
            errors.append(f"{label}: invalid origin {rec.get('origin')!r}")
        if rec.get("typeId") not in VALID_TYPE_IDS:
            errors.append(f"{label}: invalid typeId {rec.get('typeId')!r}")
        if rec.get("kind") not in VALID_KINDS:
            errors.append(f"{label}: invalid kind {rec.get('kind')!r}")
        if rec.get("inDevMetadataNav"):
            dev_nav_matched_count += 1

        parent_eid = str(rec.get("parentEntryId", "")).strip()
        parent_info = rec.get("parent") or {}
        parent_ok = False
        if not parent_eid or parent_eid not in entries_by_id:
            errors.append(f"{label}: invalid or missing parentEntryId {parent_eid!r}")
        else:
            parent_entry = entries_by_id[parent_eid]
            if rec.get("origin") != parent_entry.get("origin"):
                errors.append(
                    f"{label}: origin mismatch {rec.get('origin')!r} != parent {parent_entry.get('origin')!r}"
                )
            p_demo = str(parent_info.get("demoFile", "")).strip()
            p_route = str(parent_info.get("routeKey", "")).strip()
            p_name = str(parent_info.get("displayName", "")).strip()
            if not p_name:
                errors.append(f"{label}: missing parent displayName")
            if not p_route:
                errors.append(f"{label}: missing parent routeKey")
            if not p_demo or not (repo_root / p_demo).is_file():
                errors.append(f"{label}: missing parent demoFile '{p_demo}'")
            if p_name and p_route and p_demo and (repo_root / p_demo).is_file():
                parent_ok = True
                covered_parents.add(parent_eid)
        if parent_ok:
            parent_covered_count += 1

        # Public class / importPath verification against manifest & AST
        imp_path = str(rec.get("importPath", "")).strip()
        mod_path = str(rec.get("module", "")).strip()
        specs = _parse_import_specs(imp_path)
        api_ok = bool(specs) and bool(str(rec.get("publicClass", "")).strip())
        if not specs:
            errors.append(f"{label}: unparseable or empty importPath {imp_path!r}")
        if not str(rec.get("publicClass", "")).strip():
            errors.append(f"{label}: missing publicClass")
        if mod_path and not _module_exists(mod_path, repo_root):
            errors.append(f"{label}: module '{mod_path}' not found on disk")
            api_ok = False
        for imp_mod, sym in specs:
            if imp_mod == "qfluentwidgets":
                if manifest_top is None:
                    api_ok = False
                elif sym not in manifest_top:
                    errors.append(f"{label}: public symbol '{sym}' missing in M12 manifest")
                    api_ok = False
            else:
                if not _module_exists(imp_mod, repo_root):
                    errors.append(f"{label}: import module '{imp_mod}' not found on disk")
                    api_ok = False
                else:
                    cache_key = (imp_mod, sym)
                    found = ast_cache.get(cache_key)
                    if found is None:
                        found = _module_exports_symbol_ast(imp_mod, sym, repo_root)
                        ast_cache[cache_key] = found
                    if not found:
                        errors.append(f"{label}: symbol '{sym}' not found via AST in '{imp_mod}'")
                        api_ok = False
        if api_ok:
            api_verified_count += 1

        # Docs pages verification
        docs_pages = list(rec.get("docsPages") or [])
        if not docs_pages:
            errors.append(f"{label}: missing docsPages mapping")
        else:
            all_docs_exist = True
            for dp in docs_pages:
                if not (repo_root / dp).is_file():
                    errors.append(f"{label}: missing docs page '{dp}'")
                    all_docs_exist = False
                else:
                    unique_docs.add(dp)
            if all_docs_exist:
                docs_covered_count += 1

        # Test modules verification
        test_mods = list(rec.get("testModules") or [])
        if not test_mods:
            errors.append(f"{label}: missing testModules mapping")
        else:
            all_tests_exist = True
            for tm in test_mods:
                if not (repo_root / tm).is_file():
                    errors.append(f"{label}: missing test module '{tm}'")
                    all_tests_exist = False
                else:
                    unique_tests.add(tm)
            if all_tests_exist:
                test_covered_count += 1

        # Preview target metadata verification
        pt = rec.get("previewTarget") or {}
        if pt.get("mode") not in ("split_target", "parent_factory"):
            errors.append(f"{label}: invalid previewTarget.mode {pt.get('mode')!r}")
        if not str(pt.get("factoryModule", "")).strip():
            errors.append(f"{label}: missing previewTarget.factoryModule")
        if not str(pt.get("previewFactory", "")).strip():
            errors.append(f"{label}: missing previewTarget.previewFactory")

    uncovered_parents = [eid for eid in entries_by_id if eid not in covered_parents]
    if uncovered_parents:
        errors.append(f"uncovered parent entries in runtime catalog: {uncovered_parents}")

    total_items = len(items)
    return {
        "ok": len(errors) == 0,
        "totalItems": total_items,
        "parentEntryCount": len(entries_by_id),
        "uniqueParentEntriesCovered": len(covered_parents),
        "parentCoveredCount": parent_covered_count,
        "parentCoverage": f"{parent_covered_count}/{total_items}",
        "docsCoveredCount": docs_covered_count,
        "docsCoverage": f"{docs_covered_count}/{total_items}",
        "testCoveredCount": test_covered_count,
        "testCoverage": f"{test_covered_count}/{total_items}",
        "apiVerifiedCount": api_verified_count,
        "apiCoverage": f"{api_verified_count}/{total_items}",
        "devMetadataNavMatchedCount": dev_nav_matched_count,
        "uniqueDocsPages": len(unique_docs),
        "uniqueTestModules": len(unique_tests),
        "manifestVersion": manifest_version,
        "errors": errors,
        "warnings": warnings,
    }


def verify_runtime_previews(
    *,
    items: Optional[Sequence[Dict[str, Any]]] = None,
    entries: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Instantiate and verify preview resolution for every runtime item in offscreen mode.

    Qt imports are strictly lazy inside this function so importing ``dev_metadata``
    remains pure Python.
    """
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication, QLabel, QWidget

    from . import gallery_navigation
    from .gallery_window import _create_item_preview, _dispose_preview_widget

    src_items = list(items) if items is not None else list(gallery_navigation.ITEMS)
    src_entries = list(entries) if entries is not None else list(ALL_ENTRIES)
    entries_by_id = {str(e["id"]): e for e in src_entries}

    app = QApplication.instance() or QApplication([])
    host = QWidget()
    host.resize(960, 640)

    def _flush() -> None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()

    results: List[Dict[str, Any]] = []
    passed_count = 0
    failed_count = 0
    fallback_error_count = 0
    degraded_count = 0

    try:
        for item in src_items:
            iid = str(item.get("itemId", ""))
            eid = str(item.get("entryId", item.get("id", "")))
            origin = str(item.get("origin", ""))
            mode = "split_target" if str(item.get("targetKey", "") or "") else "parent_factory"

            if eid not in entries_by_id:
                failed_count += 1
                results.append(
                    {
                        "itemId": iid,
                        "parentEntryId": eid,
                        "origin": origin,
                        "mode": mode,
                        "ok": False,
                        "widgetClass": "",
                        "fallbackError": True,
                        "degraded": False,
                        "detail": f"parentEntryId '{eid}' missing from catalog.ALL_ENTRIES",
                    }
                )
                continue

            before_tops = {w for w in app.topLevelWidgets() if w is not host}
            widget: Optional[QWidget] = None
            err_msg = ""
            fallback_hit = ""
            degraded_hit = ""
            widget_cls = ""

            try:
                widget = _create_item_preview(item, host)
                _flush()
                if not isinstance(widget, QWidget):
                    err_msg = f"expected QWidget, got {type(widget).__name__}"
                else:
                    widget_cls = type(widget).__name__
                    label_texts = [lb.text() for lb in widget.findChildren(QLabel)]
                    for txt in label_texts:
                        if txt in _PREVIEW_ERROR_FALLBACK_TITLES:
                            fallback_hit = txt
                            break
                        if txt in _PREVIEW_DEGRADED_FALLBACK_TITLES and not degraded_hit:
                            degraded_hit = txt
            except Exception as exc:
                err_msg = f"{type(exc).__name__}: {exc}"
            finally:
                if widget is not None:
                    _dispose_preview_widget(widget)
                for extra in list(app.topLevelWidgets()):
                    if extra is not host and extra not in before_tops:
                        try:
                            _dispose_preview_widget(extra)
                        except Exception:
                            pass
                _flush()

            is_fallback_err = bool(fallback_hit)
            ok = (not err_msg) and (not is_fallback_err)
            if ok:
                passed_count += 1
            else:
                failed_count += 1
            if is_fallback_err:
                fallback_error_count += 1
            if degraded_hit:
                degraded_count += 1

            detail = err_msg or fallback_hit or degraded_hit or ""
            results.append(
                {
                    "itemId": iid,
                    "parentEntryId": eid,
                    "origin": origin,
                    "mode": mode,
                    "ok": ok,
                    "widgetClass": widget_cls,
                    "fallbackError": is_fallback_err,
                    "degraded": bool(degraded_hit),
                    "detail": detail,
                }
            )
    finally:
        host.close()
        host.deleteLater()
        _flush()

    total = len(results)
    return {
        "ok": total > 0 and failed_count == 0 and fallback_error_count == 0,
        "totalItems": total,
        "passedCount": passed_count,
        "failedCount": failed_count,
        "fallbackErrorCount": fallback_error_count,
        "degradedCount": degraded_count,
        "results": results,
    }
