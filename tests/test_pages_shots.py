# coding:utf-8
"""Acceptance tests for the 486×2 per-widget docs-site screenshot set."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import struct
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "docs" / "site"
MANIFEST_PATH = SITE_DIR / "widget-screenshot-manifest.json"
REPORT_PATH = SITE_DIR / "widget-screenshots-report.json"
DIMS_PATH = SITE_DIR / "asset-dims.js"

FORMER_REPRESENTATIVE_IDS = {
    "AppWorkflows", "AsyncPagedWindowCache", "CloseDecision", "ConversationAdapters",
    "ConversationRepository", "DesignTokensAndStyleHelpers", "DocumentRecord",
    "DrawingWorkbenchAPI", "FluentTranslator", "InfoBadgeManager", "InfoBadgePosition",
    "InfoBarManager", "InfoLevel", "PresetStore", "QConfig", "RequestEpochGuard",
    "RequestToken", "StreamingMarkdownParser", "SubmissionLock", "UndoCommand",
    "UndoRedoManager", "UndoStack", "VispyCoreModels",
    "WindowMaterialAPIs", "WorkspaceSnapshot",
    "WorkspaceUtils", "diff-parsing-models", "io_ext", "layout-helper-enums",
    "qconfig-singleton", "setTheme", "setThemeColor",
}

CODEBLOCK_MARKERS = {
    "示例代码", "导入", "常用方法", "构造签名", "适用场景",
    "Example", "Import", "Methods", "Scenarios", "Signature",
}

TRIGGER_CARD_PATTERNS = [
    r"打开预览", r"打开窗口", r"点击下方按钮", r"点击按钮", r"点击任意", r"点击菜单项",
    r"点击「", r"打开左侧 Drawer", r"打开右侧 Drawer", r"启动 FluentWindow",
    r"启动 MSFluentWindow", r"启动 SplitFluentWindow", r"启动独立", r"弹出 RoundMenu",
    r"弹出 CheckableMenu", r"弹出 SystemTrayMenu", r"弹出 AcrylicMenu", r"打开 Dialog",
    r"打开 MessageBox", r"打开 FolderListDialog", r"打开 ColorDialog", r"打开命令面板",
    r"显示 StateToolTip", r"悬停查看 ToolTip", r"悬停此标签", r"尚未启动",
    r"尚未打开对话框", r"请选择工具按钮", r"点击缺省页",
    r"Open preview", r"Open window", r"Open dialog", r"Open Dialog", r"Open MessageBox",
    r"Open FolderListDialog", r"Open ColorDialog", r"Open Command Palette",
    r"Start FluentWindow", r"Start MSFluentWindow", r"Start SplitFluentWindow",
    r"Click the button", r"Click below", r"Click any", r"Show StateToolTip",
    r"Pop up RoundMenu", r"Open Left Drawer", r"Open Right Drawer",
]

DEDICATED_PREVIEW_IDS = {
    "FluentWindow", "MSFluentWindow", "SplitFluentWindow", "FilledFluentWindow",
    "FilledMSFluentWindow", "FilledSplitFluentWindow", "FluentMainWindow",
    "TopNavigationFluentWindow", "GuideWindow", "DrawerWindow", "Drawer", "SplashScreen",
    "FluentHybridWindow", "HybridSplashScreen", "FluentWidget",
    "MessageBox", "Dialog", "MessageDialog", "MessageBoxBase", "MaskDialogBase",
    "FolderListDialog", "ColorDialog", "FlyoutDialog", "TopNavigationDialog",
    "IndeterminateProgressRingDialog", "ShortcutDialog",
    "ToolTip", "ToolTipFilter", "AcrylicToolTipFilter", "StateToolTip", "Flyout", "TeachingTip",
    "RoundMenu", "CheckableMenu", "SystemTrayMenu", "CompleterMenu", "TextEditMenu",
    "MenuBar", "MenuBarItem", "AcrylicMenu", "AcrylicCompleterMenu", "AcrylicLineEditMenu",
    "AcrylicLineEditBase",
    "Toast", "ProgressToast", "IndeterminateProgressToast", "ProgressInfoBar",
    "RoundProgressInfoBar",
    "CommandPalette", "CommandManager", "CommandBarView",
    "VerticalCommandBar", "ResponsiveCommandBar", "MovableCommandBar",
    "VerticalCommandBarView", "ResponsiveCommandBarView", "MovableCommandBarView",
    "VerticalToolPanel", "VerticalToolPanelView", "HorizontalToolPanelView",
    "ScrollableToolPanelView", "ResponsiveToolPanelView", "RoundTabBar", "RoundTabWidget",
    "NavigationPushButton", "NavigationToolButton", "NavigationBarPushButton",
    "NavigationItemHeader", "NavigationUserCard", "NavigationAvatarWidget",
    "PivotItem", "SegmentedItem", "SegmentedToolItem", "SegmentedToggleToolItem",
    "TopNavigationBar", "TabWidget", "FlipImageDelegate", "VerticalFlipView",
    "FilledNavigationBar", "FilledMSNavigationBar",
    "FrozenColumnTableView", "FilterBuilder", "PropertyInspector", "DocumentTabView",
    "WorkspaceManager", "AutoHideDockManager", "TaskCenter", "LogConsole",
    "NotificationCenter", "StreamingSceneView", "SurfacePicker", "SceneProject",
    "ConversationWorkspace", "ConversationCoordinator", "MockEventReplayer",
    "WindowMaterialController", "WindowMaterial", "InteractiveDrawingWidget",
    "theme-designer", "theme-style-guide", "icon-guide",
}

VISUAL_DEDICATED_IDS = {
    "AsyncFormWizard", "CardWidget", "CardSeparator", "ExpandLayout", "VBoxLayout",
    "ComboBoxMenu", "CompleterMenu", "CommandPalette", "MenuBar", "MenuDelegate",
    "MessageDialog", "MaskDialogBase", "ToolTip", "TeachingTipTailPosition",
    "FlyoutAnimation", "PixmapLabel", "ScrollBar", "SmoothScroll", "SmoothScrollBar",
    "SmoothScrollDelegate", "ScrollBarHandleDisplayMode", "PipsScrollButtonDisplayMode",
    "HollowHandleStyle", "FlipImageDelegate", "VerticalFlipView", "FluentTreeGrid",
    "VirtualListView", "LazyTreeGridModel", "GroupedDataModel", "PagedDataGridModel",
    "PagedDataSourceController", "DataFormBinder", "DataEditHistory",
    "RemoteSearchSelector", "RemoteSingleSelector", "RemoteMultiSelector",
    "ResponsiveWorkspace", "CompactPane", "FluentDockHost", "DrawingViewWorkbench",
    "DrawingViewWorkbenchBlank", "MediaPlayer", "MediaPlayerBase", "MediaPlayBarBase",
    "MediaPlayBarButton", "VolumeView", "GraphicsVideoItem", "NavigationWidget",
    "NavigationBar", "NavigationTreeWidget", "NavigationSeparator",
    "NavigationDisplayMode", "AcrylicBrush", "AcrylicWidget", "AcrylicLabel",
    "AcrylicFlyoutView", "AcrylicFlyoutViewBase", "AcrylicLineEditBase",
    "AcrylicToolTipFilter", "AcrylicMenu", "AcrylicCheckableMenu",
    "AcrylicSystemTrayMenu", "AcrylicCheckableSystemTrayMenu", "AcrylicCompleterMenu",
    "AcrylicLineEditMenu", "AcrylicComboBoxSettingCard", "FluentWidget", "FluentTitleBar",
    "MSFluentTitleBar", "SplitTitleBar", "FluentWidgetTitleBar",
    "FluentTitleBarButton", "FluentHybridWindow", "HybridSplashScreen",
    "DatePickerBase", "TimePickerBase", "BreadcrumbWidget", "BreadcrumbItem",
    "SceneCitationCard", "SceneCitationList", "SuggestionCard", "SuggestionCardGroup",
    "ExtendedToolCallCard", "EditableApprovalCard", "AttachmentChip", "AttachmentStrip",
    "VirtualMessageRowWidget", "ScrollAnchor", "material_surface",
    "window-material-acceptance", "theme-designer", "icon-browser", "icon-guide",
    "multi-document-workspace", "paged-data-workspace", "theme-style-guide",
}

NEW_BASIC_WIDGET_IDS = {
    "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
    "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
    "VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar",
}

STANDARD_WIDTH = 1000
WIDE_WIDTH = 1200
MIN_HEIGHT = 260
MAX_HEIGHT = 900


def _load_js_object(path: Path, var_name: str):
    raw = path.read_text(encoding="utf-8")
    m = re.search(rf"window\.{var_name}\s*=\s*(\{{[\s\S]*\}}|\[[\s\S]*\])\s*;?\s*$", raw)
    if not m:
        raise AssertionError(f"Could not parse window.{var_name} from {path}")
    return json.loads(m.group(1))


def _png_size(path: Path):
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"Not a valid PNG: {path}")
    return struct.unpack(">II", data[16:24])


def _en_path(expected_path: str) -> str:
    assert expected_path.startswith("assets/")
    return "assets/en/" + expected_path[len("assets/"):]


class TestPagesShots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        cls.widgets = cls.manifest["widgets"]
        cls.report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        cls.by_key = {(str(r["id"]), str(r["language"])): r for r in cls.report["records"]}
        cls.zh = _load_js_object(SITE_DIR / "data-ia.js", "DOCS_IA")
        cls.en = _load_js_object(SITE_DIR / "data-ia.en.js", "DOCS_IA_EN")
        cls.dims = _load_js_object(DIMS_PATH, "ASSET_DIMS")

    def test_manifest_has_486_widgets_with_expected_paths(self):
        self.assertEqual(self.manifest["widgetCount"], 486)
        self.assertEqual(len(self.widgets), 486)
        ids = [w["id"] for w in self.widgets]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in self.widgets:
            self.assertEqual(entry["expectedPath"], f"assets/widgets/{entry['category']}/{entry['id']}.png")
            self.assertTrue(entry["needsDedicatedScreenshot"])

    def test_all_zh_en_screenshots_exist_as_valid_png(self):
        for entry in self.widgets:
            for lang, rel in (("zh", entry["expectedPath"]), ("en", _en_path(entry["expectedPath"]))):
                path = SITE_DIR / rel
                with self.subTest(lang=lang, id=entry["id"]):
                    self.assertTrue(path.is_file(), f"Missing screenshot {rel}")
                    self.assertGreater(path.stat().st_size, 2000, f"Too small screenshot {rel}")
                    w, h = _png_size(path)
                    self.assertIn(w, (STANDARD_WIDTH, WIDE_WIDTH), f"Unexpected width {w} for {rel}")
                    self.assertGreaterEqual(h, MIN_HEIGHT, f"Unexpected height {h} for {rel}")
                    self.assertLessEqual(h, MAX_HEIGHT, f"Unexpected height {h} for {rel}")

    def test_hashes_are_unique_per_language_and_report_matches_files(self):
        for lang in ("zh", "en"):
            seen = {}
            for entry in self.widgets:
                rel = entry["expectedPath"] if lang == "zh" else _en_path(entry["expectedPath"])
                path = SITE_DIR / rel
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                record = self.by_key[(entry["id"], lang)]
                self.assertEqual(record["path"], rel)
                w, h = _png_size(path)
                self.assertEqual(record["width"], w)
                self.assertEqual(record["height"], h)
                self.assertEqual(record["sha256"], digest)
                if digest in seen:
                    self.fail(f"Duplicate {lang} screenshot hash between {seen[digest]} and {entry['id']}")
                seen[digest] = entry["id"]
            self.assertEqual(len(seen), len(self.widgets))

    def test_report_covers_all_widgets_and_english_has_no_cjk_audit_failures(self):
        self.assertEqual(len(self.report["records"]), 486 * 2)
        for entry in self.widgets:
            for lang in ("zh", "en"):
                rec = self.by_key[(entry["id"], lang)]
                self.assertEqual(rec["language"], lang)
                self.assertIn(rec["source"].split(":", 1)[0], ("curated", "class", "preview"))
                if lang == "en":
                    self.assertEqual(rec["cjkRemaining"], [], f"English CJK remains for {entry['id']}")
                if entry["id"] == "scene-viewer-page":
                    self.assertEqual(rec["source"], "curated:scene-viewer-page")
                    self.assertNotIn("prepareError", rec)

    def test_no_representative_codeblock_panels_remain(self):
        representative_records = [
            f"{wid} ({lang})"
            for (wid, lang), rec in self.by_key.items()
            if str(rec["source"]).startswith("representative")
        ]
        self.assertEqual(representative_records, [], f"Representative code-block panels remain: {representative_records[:6]}")
        for wid in sorted(FORMER_REPRESENTATIVE_IDS):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                with self.subTest(id=wid, lang=lang):
                    self.assertEqual(rec["source"], f"preview:{wid}", f"{wid} ({lang}) must use its dedicated visual preview")
                    for key in ("previewError", "curatedError", "classError", "prepareError"):
                        self.assertNotIn(key, rec, f"{wid} ({lang}) had {key}: {rec.get(key)}")
                    texts = [str(t).strip() for t in (rec.get("visibleTexts") or [])]
                    self.assertTrue(texts, f"{wid} ({lang}) missing visibleTexts audit")
                    hits = [t for t in texts if t in CODEBLOCK_MARKERS]
                    self.assertEqual(hits, [], f"{wid} ({lang}) still shows code-block metadata panels: {hits}")
        render_src = (REPO_ROOT / "scripts" / "render_widget_screenshots.py").read_text(encoding="utf-8")
        audit_src = (REPO_ROOT / "scripts" / "audit_widget_screenshots.py").read_text(encoding="utf-8")
        self.assertNotIn("_build_representative_body", render_src)
        self.assertNotIn("示例代码", render_src)
        self.assertNotIn("NON_VISUAL_REPRESENTATIVE_IDS", audit_src)
        self.assertIn("representativeCount", audit_src)
        for wid in sorted(VISUAL_DEDICATED_IDS):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                self.assertNotEqual(rec["source"], "representative", f"{wid} ({lang}) must be a real Qt preview")
        for wid in ("AsyncFormWizard", "FluentTreeGrid", "ResponsiveWorkspace", "DrawingViewWorkbench", "theme-designer", "icon-browser", "paged-data-workspace", "multi-document-workspace"):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                self.assertEqual(rec["source"], f"preview:{wid}", f"{wid} ({lang}) dedicated preview expected")

    def test_no_trigger_cards_or_preview_errors_remain(self):
        trigger_re = re.compile("|".join(f"(?:{p})" for p in TRIGGER_CARD_PATTERNS))
        for entry in self.widgets:
            for lang in ("zh", "en"):
                rec = self.by_key[(entry["id"], lang)]
                with self.subTest(id=entry["id"], lang=lang):
                    for key in ("previewError", "curatedError", "classError"):
                        self.assertNotIn(key, rec, f"{entry['id']} ({lang}) had {key}: {rec.get(key)}")
                    hits = [t for t in (rec.get("visibleTexts") or []) if trigger_re.search(str(t))]
                    self.assertEqual(hits, [], f"{entry['id']} ({lang}) still shows trigger-card copy: {hits}")
                    self.assertTrue(rec.get("visibleTexts"), f"{entry['id']} ({lang}) missing visibleTexts audit")

    def test_english_visible_texts_have_no_cjk(self):
        cjk = re.compile(r"[\u4e00-\u9fff]")
        for entry in self.widgets:
            rec = self.by_key[(entry["id"], "en")]
            bad = [t for t in (rec.get("visibleTexts") or []) if cjk.search(str(t))]
            self.assertEqual(bad, [], f"English visible text retains CJK for {entry['id']}: {bad[:3]}")

    def test_dedicated_visual_ids_render_real_previews(self):
        curated_expected = {
            "theme-designer", "icon-browser", "window-material-acceptance",
        }
        for wid in sorted(DEDICATED_PREVIEW_IDS - curated_expected):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                with self.subTest(id=wid, lang=lang):
                    self.assertEqual(rec["source"], f"preview:{wid}", f"{wid} ({lang}) must use its real FluentKit preview")
        for wid in ("theme-designer", "icon-browser", "window-material-acceptance"):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                self.assertEqual(rec["source"], f"preview:{wid}")

    def test_audit_report_records_all_controls_without_open_problems(self):
        audit_path = SITE_DIR / "widget-screenshot-audit.json"
        self.assertTrue(audit_path.is_file(), "widget-screenshot-audit.json must be generated")
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        self.assertEqual(audit["summary"]["widgetCount"], 486)
        self.assertEqual(len(audit["widgets"]), 486)
        self.assertEqual(audit["summary"]["triggerCardRemaining"], 0)
        self.assertEqual(audit["summary"].get("representativeCount", 0), 0)
        self.assertEqual(audit["summary"]["unexpectedRepresentative"], 0)
        self.assertEqual(audit["summary"].get("retainedNonVisual", 0), 0)
        self.assertEqual(audit["summary"].get("codeBlockPanelRemaining", 0), 0)
        self.assertEqual(audit.get("retainedNonVisualIds", []), [])
        for wid in sorted(FORMER_REPRESENTATIVE_IDS):
            row = next(w for w in audit["widgets"] if w["id"] == wid)
            self.assertEqual(row["source"], f"preview:{wid}", f"audit row for {wid} must use preview:{wid}")
        self.assertEqual(audit["summary"]["previewErrors"], 0)
        self.assertEqual(audit["summary"]["cjkErrors"], 0)
        self.assertEqual(audit["summary"]["widthErrors"], 0)
        self.assertEqual(audit["summary"]["duplicateHashes"], 0)
        self.assertEqual(audit["summary"]["missingRecords"], 0)
        self.assertEqual(audit["problems"], [])
        self.assertTrue((SITE_DIR / "widget-screenshot-audit.md").is_file())

    def test_new_basic_chart_drawing_ai_widgets_have_real_unique_screenshots(self):
        by_id = {w["id"]: w for w in self.widgets}
        chart_ids = {
            "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
            "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
        }
        vispy_ids = {"VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar"}
        self.assertEqual(NEW_BASIC_WIDGET_IDS, chart_ids | vispy_ids)

        for wid in sorted(NEW_BASIC_WIDGET_IDS):
            self.assertIn(wid, by_id)
            self.assertEqual(by_id[wid]["origin"], "custom")
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                with self.subTest(id=wid, lang=lang):
                    self.assertEqual(rec["source"], f"preview:{wid}")
                    for key in ("previewError", "curatedError", "classError", "prepareError"):
                        self.assertNotIn(key, rec, f"{wid} ({lang}) had {key}: {rec.get(key)}")
                    self.assertTrue(rec.get("visibleTexts"), f"{wid} ({lang}) missing visibleTexts")
                    self.assertFalse(str(rec["source"]).startswith("representative"))

        for wid in sorted(chart_ids):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                with self.subTest(id=wid, lang=lang):
                    self.assertEqual(rec.get("backend"), "windows QtWebEngine Chromium")
                    self.assertTrue(rec.get("webCanvasReady"))
                    self.assertTrue(rec.get("chartTitle"), f"{wid} ({lang}) missing chart title evidence")
        for wid in sorted(vispy_ids):
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                with self.subTest(id=wid, lang=lang):
                    self.assertIn("OpenGL", str(rec.get("backend", "")))
                    self.assertGreaterEqual(int(rec.get("layers") or 0), 1)
                    self.assertGreaterEqual(int(rec.get("glUniqueColors") or 0), 4)

        seen_zh = set()
        seen_en = set()
        for wid in sorted(NEW_BASIC_WIDGET_IDS):
            entry = by_id[wid]
            zh_digest = hashlib.sha256((SITE_DIR / entry["expectedPath"]).read_bytes()).hexdigest()
            en_digest = hashlib.sha256((SITE_DIR / _en_path(entry["expectedPath"])).read_bytes()).hexdigest()
            self.assertNotEqual(zh_digest, en_digest, f"{wid} reuses one screenshot for zh and en")
            self.assertNotIn(zh_digest, seen_zh, f"duplicate zh screenshot hash for {wid}")
            self.assertNotIn(en_digest, seen_en, f"duplicate en screenshot hash for {wid}")
            seen_zh.add(zh_digest)
            seen_en.add(en_digest)

        moved_expected = {
            "EChartsWidget": "charts",
            "EChartsWidgetStrict": "charts",
            "VispyWidget2D": "drawing",
            "VispyWidget3D": "drawing",
            "DrawingView": "drawing",
            "InteractiveDrawingWidget": "drawing",
            "ScenePropertyPanel": "drawing",
            "ScenePropertyBinder": "drawing",
            "LayerPanel": "drawing",
            "AxisIndicator": "drawing",
            "ViewCube": "drawing",
            "ScaleBar": "drawing",
            "MeasureTool": "drawing",
            "ChatConversationView": "ai",
            "ChatMessageWidget": "ai",
            "CodeBlockWidget": "ai",
            "ChatBubble": "ai",
            "StreamingChatView": "ai",
            "assistant-panel": "ai",
            "ToolCallCard": "ai",
            "DiffView": "ai",
            "ApprovalCard": "ai",
            "CitationView": "ai",
            "ExtendedToolCallCard": "ai",
            "EditableApprovalCard": "ai",
            "SuggestionCard": "ai",
            "SuggestionCardGroup": "ai",
            "AttachmentChip": "ai",
            "AttachmentStrip": "ai",
            "SceneCitationCard": "ai",
            "SceneCitationList": "ai",
            "StreamingMarkdownParser": "ai",
            "diff-parsing-models": "ai",
            "RemoteSearchSelector": "data",
            "RemoteSingleSelector": "data",
            "RemoteMultiSelector": "data",
            "AsyncFormWizard": "data",
            "VirtualListView": "data",
            "LazyTreeGridModel": "data",
            "GroupedDataModel": "data",
            "PagedDataGridModel": "data",
            "PagedDataSourceController": "data",
            "FilterBuilder": "data",
            "PropertyInspector": "data",
            "DataFormBinder": "data",
            "DataEditHistory": "data",
            "ResponsiveWorkspace": "layout",
            "CompactPane": "layout",
            "FluentDockHost": "layout",
            "DocumentTabView": "navigation",
            "TaskCenter": "feedback",
            "LogConsole": "feedback",
            "NotificationCenter": "feedback",
        }
        for wid, category in moved_expected.items():
            entry = by_id[wid]
            with self.subTest(moved=wid):
                self.assertEqual(entry["category"], category)
                self.assertEqual(entry["expectedPath"], f"assets/widgets/{category}/{wid}.png")
                self.assertTrue((SITE_DIR / entry["expectedPath"]).is_file())
                self.assertTrue((SITE_DIR / _en_path(entry["expectedPath"])).is_file())
                for lang in ("zh", "en"):
                    rec = self.by_key[(wid, lang)]
                    self.assertFalse(str(rec["source"]).startswith("representative"))
                    self.assertEqual(rec["path"], entry["expectedPath"] if lang == "zh" else _en_path(entry["expectedPath"]))

        charts_page = (SITE_DIR / "pages" / "basic-charts.html").read_text(encoding="utf-8")
        drawing_page = (SITE_DIR / "pages" / "basic-drawing.html").read_text(encoding="utf-8")
        ai_page = (SITE_DIR / "pages" / "basic-ai.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/charts/LineChart.png", charts_page)
        self.assertIn("../assets/widgets/charts/Chart3D.png", charts_page)
        self.assertIn("../assets/widgets/drawing/ImageAsset.png", drawing_page)
        self.assertIn("../assets/widgets/drawing/GlbAsset.png", drawing_page)
        self.assertIn("../assets/widgets/ai/StreamingChatView.png", ai_page)
        self.assertIn("../assets/widgets/ai/ChatConversationView.png", ai_page)

    def test_workbench_canvas_audit_is_english_and_recorded(self):
        expectations = {
            "DrawingViewWorkbench": (
                ["Warehouse 01 Layout", "Staging Zone A", "Review Zone", "Charging Zone", "Rack 01", "Stations", "Paths", "Functional Zones", "Select"],
                ["一号仓库布局", "备货区 A", "货架区 01", "站点", "功能区域", "选择"],
            ),
            "DrawingViewWorkbenchBlank": (
                ["Blank Canvas", "Blank canvas", "Stations", "Paths", "Functional Zones", "Select"],
                ["空白画布", "站点", "功能区域", "选择"],
            ),
        }
        cjk = re.compile(r"[\u4e00-\u9fff]")
        for wid, (en_tokens, zh_tokens) in expectations.items():
            for lang in ("zh", "en"):
                rec = self.by_key[(wid, lang)]
                self.assertEqual(rec["source"], f"preview:{wid}")
                self.assertGreater(rec.get("shotAuditCount", 0), 20, f"{wid} {lang} missing shot audit inventory")
                texts = rec.get("shotAuditTexts") or []
                self.assertTrue(texts)
                joined = "\n".join(texts)
                if lang == "en":
                    self.assertEqual([t for t in texts if cjk.search(t)], [], f"CJK in {wid} en inventory")
                    for token in en_tokens:
                        self.assertIn(token, joined, f"{wid} en audit missing {token!r}")
                else:
                    self.assertTrue(any(cjk.search(t) for t in texts), f"{wid} zh should stay Chinese")
                    for token in zh_tokens:
                        self.assertIn(token, joined, f"{wid} zh audit missing {token!r}")

    def test_view_cube_english_labels_and_eng_drawing_audit(self):
        from fluentkit.components.vispy.scene_overlays import _CUBE_FACES, _CUBE_FACES_EN

        cjk = re.compile(r"[\u4e00-\u9fff]")
        self.assertEqual([f[1] for f in _CUBE_FACES_EN], ["Top", "Bottom", "Front", "Back", "Right", "Left"])
        self.assertTrue(all(not cjk.search(f[1]) for f in _CUBE_FACES_EN))
        self.assertTrue(any(cjk.search(f[1]) for f in _CUBE_FACES))
        # All eng-drawing English records must be free of residual Chinese (including inventory when present).
        eng_drawing_ids = [w["id"] for w in self.widgets if w["category"] == "eng-drawing"]
        self.assertIn("DrawingViewWorkbench", eng_drawing_ids)
        for wid in eng_drawing_ids:
            rec = self.by_key[(wid, "en")]
            self.assertEqual(rec["cjkRemaining"], [], f"CJK remains in {wid}")
            self.assertEqual([t for t in (rec.get("shotAuditTexts") or []) if cjk.search(t)], [], wid)
            self.assertFalse(str(rec["source"]).startswith("representative"), wid)

    def test_data_ia_references_new_per_widget_screenshots(self):
        for lang, ia in (("zh", self.zh), ("en", self.en)):
            for page in ia["pages"]:
                for group in page["widgetGroups"]:
                    for widget in group["widgets"]:
                        expected = f"assets/widgets/{widget['category']}/{widget['id']}.png"
                        with self.subTest(lang=lang, id=widget["id"]):
                            self.assertEqual(widget["expectedImage"], expected)
                            self.assertEqual(widget["image"], expected)
                            self.assertTrue(widget.get("images"), "missing images")
                            self.assertEqual(widget["images"][0]["src"], expected)
                            self.assertTrue((SITE_DIR / expected).is_file())
                            self.assertTrue((SITE_DIR / _en_path(expected)).is_file())

    def test_asset_dims_include_all_new_screenshots(self):
        for entry in self.widgets:
            for rel in (entry["expectedPath"], _en_path(entry["expectedPath"])):
                with self.subTest(rel=rel):
                    self.assertIn(rel, self.dims)
                    self.assertEqual(self.dims[rel], list(_png_size(SITE_DIR / rel)))

    def test_generated_static_pages_include_new_screenshot_paths(self):
        zh_page = (SITE_DIR / "pages" / "basic-input.html").read_text(encoding="utf-8")
        en_page = (SITE_DIR / "en" / "pages" / "basic-input.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/input/PushButton.png", zh_page)
        self.assertIn("../../assets/en/widgets/input/PushButton.png", en_page)
        zh_html = "\n".join(p.read_text(encoding="utf-8") for p in sorted((SITE_DIR / "pages").glob("*.html")))
        en_html = "\n".join(p.read_text(encoding="utf-8") for p in sorted((SITE_DIR / "en" / "pages").glob("*.html")))
        for entry in self.widgets:
            self.assertIn(entry["expectedPath"], zh_html, f"zh pages miss {entry['expectedPath']}")
            self.assertIn(_en_path(entry["expectedPath"]), en_html, f"en pages miss {entry['expectedPath']}")

    def test_english_scrubber_removes_chinese_copy(self):
        from PySide6.QtWidgets import QApplication

        from examples.liber_gallery.preview_i18n import collect_cjk_texts
        from scripts.render_widget_screenshots import _scrub_cjk_tree_en

        app = QApplication.instance() or QApplication([])
        from fluentkit import BodyLabel, SimpleCardWidget, StrongBodyLabel

        root = SimpleCardWidget()
        StrongBodyLabel("中文标题", root)
        label = BodyLabel("这是一段中文说明文字，用于测试英文截图清洗。", root)
        self.assertTrue(collect_cjk_texts(root, visible_only=False))
        _scrub_cjk_tree_en(root, "SampleWidget")
        app.processEvents()
        remaining = collect_cjk_texts(root, visible_only=False)
        self.assertEqual(remaining, [])
        self.assertFalse(re.search(r"[\u4e00-\u9fff]", label.text()))
        root.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
