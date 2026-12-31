import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "docs" / "site"


def _load_js_object(path: Path, var_name: str):
    raw = path.read_text(encoding="utf-8")
    payload = raw.split("=", 1)[1].strip().rstrip(";")
    return json.loads(payload)


def _all_widgets(ia):
    for page in ia["pages"]:
        for group in page["widgetGroups"]:
            for widget in group["widgets"]:
                yield page, group, widget


class TestPagesIAData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.zh = _load_js_object(SITE_DIR / "data-ia.js", "DOCS_IA")
        cls.en = _load_js_object(SITE_DIR / "data-ia.en.js", "DOCS_IA_EN")
        cls.manifest = json.loads((SITE_DIR / "widget-screenshot-manifest.json").read_text(encoding="utf-8"))

    def test_three_top_level_sections_and_categories(self):
        expected_sections = {
            "basic": [
                "input", "layout", "cards", "data", "navigation", "menu", "windows",
                "feedback", "icons", "appearance", "multimedia", "charts", "drawing", "ai",
            ],
            "material": ["material"],
            "engineering": ["eng-data", "eng-workspace", "eng-drawing", "eng-ai", "eng-charts"],
        }
        for lang, ia in (("zh", self.zh), ("en", self.en)):
            with self.subTest(lang=lang):
                self.assertEqual([s["id"] for s in ia["sections"]], list(expected_sections))
                for sec in ia["sections"]:
                    self.assertEqual([c["id"] for c in sec["categories"]], expected_sections[sec["id"]])
                nav_section_groups = [g for g in ia["nav"]["groups"] if g["kind"] == "section"]
                self.assertEqual([g["sectionId"] for g in nav_section_groups], list(expected_sections))

    def test_subcategories_and_classification_fixes(self):
        by_id = {p["id"]: p for p in self.zh["pages"]}
        input_groups = {g["id"]: g for g in by_id["basic-input"]["widgetGroups"]}
        self.assertEqual(
            [g["id"] for g in by_id["basic-input"]["widgetGroups"]],
            [
                "input-buttons", "input-selection", "input-combobox", "input-text",
                "input-numeric", "input-datetime", "input-color", "input-path-shortcut",
            ],
        )
        names = lambda group: {w["name"] for w in group["widgets"]}
        self.assertIn("NumberBox", names(input_groups["input-numeric"]))
        self.assertIn("UnitSpinBox", names(input_groups["input-numeric"]))
        self.assertIn("PathPicker", names(input_groups["input-path-shortcut"]))
        self.assertIn("ChatInput", names(input_groups["input-text"]))
        material_groups = {g["id"]: g for g in by_id["materials"]["widgetGroups"]}
        self.assertEqual(list(material_groups), ["material-window", "material-adapted", "material-theme"])
        self.assertIn("AcrylicBrush", names(material_groups["material-adapted"]))
        self.assertIn("AcrylicMenu", names(material_groups["material-adapted"]))
        material_names = {w["name"] for w in material_groups["material-adapted"]["widgets"]}
        self.assertNotIn("MediaPlayer", material_names)
        media_groups = {g["id"]: g for g in by_id["basic-multimedia"]["widgetGroups"]}
        self.assertEqual(
            [g["id"] for g in by_id["basic-multimedia"]["widgetGroups"]],
            ["multimedia-player", "multimedia-image-tools", "multimedia-audio-drop", "multimedia-carousel-timeline", "multimedia-other"],
        )
        self.assertIn("MediaPlayer", names(media_groups["multimedia-player"]))
        self.assertIn("VideoWidget", names(media_groups["multimedia-player"]))
        self.assertIn("ImageWatermarkWidget", names(media_groups["multimedia-image-tools"]))
        self.assertIn("AudiowaveformWidget", names(media_groups["multimedia-audio-drop"]))
        self.assertIn("HorizontalCarousel", names(media_groups["multimedia-carousel-timeline"]))
        feedback_groups = {g["id"]: g for g in by_id["basic-feedback"]["widgetGroups"]}
        self.assertIn("Dialog", names(feedback_groups["feedback-dialog"]))
        self.assertIn("MessageBox", names(feedback_groups["feedback-dialog"]))
        self.assertEqual(
            {"StatusBadge", "Tag", "StatusBar"} & names(feedback_groups["feedback-status"]),
            {"StatusBadge", "Tag", "StatusBar"},
        )

    def test_basic_categories_charts_drawing_ai_and_moved_ownership(self):
        new_chart_ids = {
            "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
            "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
        }
        new_drawing_ids = {"VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar"}
        for lang, ia in (("zh", self.zh), ("en", self.en)):
            by_id = {p["id"]: p for p in ia["pages"]}

            def group_page(page_id):
                return {g["id"]: g for g in by_id[page_id]["widgetGroups"]}

            def ids(group):
                return [w["id"] for w in group["widgets"]]

            charts = group_page("basic-charts")
            self.assertEqual(
                list(charts),
                ["charts-widgets", "charts-line-area", "charts-bar", "charts-part", "charts-stat", "charts-advanced"],
            )
            self.assertEqual(set(ids(charts["charts-widgets"])), {"EChartsWidget", "EChartsWidgetStrict"})
            self.assertEqual(set(ids(charts["charts-line-area"])), {"LineChart", "AreaChart"})
            self.assertEqual(set(ids(charts["charts-bar"])), {"BarChart"})
            self.assertEqual(set(ids(charts["charts-part"])), {"PieChart", "DonutChart"})
            self.assertEqual(set(ids(charts["charts-stat"])), {"ScatterChart", "RadarChart", "GaugeChart"})
            self.assertEqual(set(ids(charts["charts-advanced"])), {"CandlestickChart", "TreemapChart", "MapChart", "Chart3D"})
            all_chart_ids = set().union(*(set(ids(g)) for g in charts.values()))
            self.assertEqual(all_chart_ids, {"EChartsWidget", "EChartsWidgetStrict"} | new_chart_ids)

            drawing = group_page("basic-drawing")
            self.assertEqual(list(drawing), ["drawing-canvas", "drawing-assets", "drawing-scene-panel"])
            self.assertEqual(
                set(ids(drawing["drawing-canvas"])),
                {"VispyWidget2D", "VispyWidget3D", "DrawingView", "InteractiveDrawingWidget", "VispySceneView"},
            )
            self.assertEqual(set(ids(drawing["drawing-assets"])), {"ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset"})
            self.assertEqual(
                set(ids(drawing["drawing-scene-panel"])),
                {"ScenePropertyPanel", "ScenePropertyBinder", "LayerPanel", "AxisIndicator", "ViewCube", "ScaleBar", "MeasureTool", "ColorBar"},
            )
            all_drawing_ids = set().union(*(set(ids(g)) for g in drawing.values()))
            self.assertEqual(
                all_drawing_ids,
                {
                    "VispyWidget2D", "VispyWidget3D", "DrawingView", "InteractiveDrawingWidget",
                    "ScenePropertyPanel", "ScenePropertyBinder", "LayerPanel", "AxisIndicator",
                    "ViewCube", "ScaleBar", "MeasureTool",
                } | new_drawing_ids,
            )

            ai = group_page("basic-ai")
            self.assertEqual(
                list(ai),
                ["ai-native-chat", "ai-web-chat", "ai-assistant", "ai-cards", "ai-attachments", "ai-parsing"],
            )
            self.assertEqual(
                set(ids(ai["ai-native-chat"])),
                {"ChatConversationView", "ChatMessageWidget", "CodeBlockWidget", "ChatBubble"},
            )
            self.assertEqual(set(ids(ai["ai-web-chat"])), {"StreamingChatView"})
            self.assertEqual(set(ids(ai["ai-assistant"])), {"assistant-panel"})
            self.assertTrue(any("AssistantPanel" in w["name"] for w in ai["ai-assistant"]["widgets"]))
            self.assertEqual(
                set(ids(ai["ai-cards"])),
                {
                    "ToolCallCard", "DiffView", "ApprovalCard", "CitationView",
                    "ExtendedToolCallCard", "EditableApprovalCard", "SuggestionCard", "SuggestionCardGroup",
                },
            )
            self.assertEqual(
                set(ids(ai["ai-attachments"])),
                {"AttachmentChip", "AttachmentStrip", "SceneCitationCard", "SceneCitationList"},
            )
            self.assertEqual(set(ids(ai["ai-parsing"])), {"StreamingMarkdownParser", "diff-parsing-models"})

            data = group_page("basic-data")
            self.assertEqual(
                list(data),
                [
                    "data-list-tree", "data-table", "data-grid-virtual", "data-models",
                    "data-property-form", "data-filter-binding", "data-remote-select",
                    "data-async-wizard", "data-pager",
                ],
            )
            self.assertEqual(set(ids(data["data-grid-virtual"])), {"FluentTreeGrid", "VirtualListView"})
            self.assertEqual(
                set(ids(data["data-models"])),
                {"LazyTreeGridModel", "GroupedDataModel", "PagedDataGridModel", "PagedDataSourceController"},
            )
            self.assertEqual(
                set(ids(data["data-filter-binding"])),
                {"FilterBuilder", "PropertyInspector", "DataFormBinder", "DataEditHistory"},
            )
            self.assertEqual(
                set(ids(data["data-remote-select"])),
                {"RemoteSearchSelector", "RemoteSingleSelector", "RemoteMultiSelector"},
            )
            self.assertEqual(set(ids(data["data-async-wizard"])), {"AsyncFormWizard"})

            layout = group_page("basic-layout")
            self.assertEqual(
                list(layout),
                ["layout-containers", "layout-split-master", "layout-dock", "layout-responsive", "layout-scroll"],
            )
            self.assertEqual(
                set(ids(layout["layout-responsive"])),
                {"ResponsiveWorkspace", "CompactPane", "FluentDockHost"},
            )

            nav = group_page("basic-navigation")
            self.assertIn("DocumentTabView", ids(nav["nav-tabs-pager"]))

            feedback = group_page("basic-feedback")
            self.assertIn("feedback-tasks", feedback)
            self.assertEqual(set(ids(feedback["feedback-tasks"])), {"TaskCenter", "LogConsole", "NotificationCenter"})

            eng_data = group_page("engineering-data")
            self.assertEqual(list(eng_data), ["eng-data-a5-request", "eng-data-a6-workflow"])
            self.assertEqual(
                set(ids(eng_data["eng-data-a5-request"])),
                {"RequestEpochGuard", "RequestToken", "SubmissionLock", "AsyncPagedWindowCache"},
            )
            self.assertEqual(
                set(ids(eng_data["eng-data-a6-workflow"])),
                {"AppWorkflows", "file-manager-page", "paged-data-workspace"},
            )

            eng_ws = group_page("engineering-workspace")
            self.assertEqual(
                list(eng_ws),
                [
                    "eng-workspace-b1-doc-tabs", "eng-workspace-b2-workspace",
                    "eng-workspace-b3-dock", "eng-workspace-b4-undo", "eng-workspace-b5-task",
                ],
            )
            self.assertEqual(
                set().union(*(set(ids(g)) for g in eng_ws.values())),
                {
                    "WorkspaceManager", "WorkspaceSnapshot", "PresetStore", "AutoHideDockManager",
                    "UndoRedoManager", "UndoCommand", "UndoStack", "WorkspaceUtils",
                    "DocumentRecord", "CloseDecision", "layout-helper-enums", "multi-document-workspace",
                },
            )

            eng_drawing = group_page("engineering-drawing")
            self.assertEqual(list(eng_drawing), ["eng-drawing-c2-workbench", "eng-drawing-c3-scene", "eng-drawing-c5-model-protocol"])
            self.assertEqual(
                set().union(*(set(ids(g)) for g in eng_drawing.values())),
                {
                    "DrawingViewWorkbench", "DrawingViewWorkbenchBlank", "scene-viewer-page",
                    "StreamingSceneView", "SurfacePicker", "SceneProject",
                    "VispyCoreModels", "DrawingWorkbenchAPI", "io_ext",
                },
            )

            eng_ai = group_page("engineering-ai")
            self.assertEqual(list(eng_ai), ["eng-ai-d4-multi-session", "eng-ai-d5-adapters"])
            self.assertEqual(
                set().union(*(set(ids(g)) for g in eng_ai.values())),
                {
                    "ConversationWorkspace", "VirtualMessageList", "VirtualMessageRowWidget",
                    "ScrollAnchor", "ConversationCoordinator", "ConversationRepository",
                    "MockEventReplayer", "ConversationAdapters",
                },
            )

            eng_charts = group_page("engineering-charts")
            self.assertEqual(list(eng_charts), ["eng-charts-manager"])
            self.assertEqual(ids(eng_charts["eng-charts-manager"]), ["ChartManager"])

    def test_new_chart_drawing_ai_manifest_entries(self):
        new_ids = {
            "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
            "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
            "VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar",
        }
        manifest_by_id = {w["id"]: w for w in self.manifest["widgets"]}
        for wid in sorted(new_ids):
            entry = manifest_by_id[wid]
            self.assertEqual(entry["origin"], "custom")
            self.assertEqual(entry["expectedPath"], f"assets/widgets/{entry['category']}/{wid}.png")
            self.assertTrue((SITE_DIR / entry["expectedPath"]).is_file(), entry["expectedPath"])
            en_rel = "assets/en/" + entry["expectedPath"][len("assets/"):]
            self.assertTrue((SITE_DIR / en_rel).is_file(), en_rel)
        expected_presets = {
            "LineChart": "basic_line_chart",
            "AreaChart": "area_chart",
            "BarChart": "basic_bar_chart",
            "PieChart": "rounded_pie_chart",
            "DonutChart": "donut_chart",
            "ScatterChart": "basic_scatter_chart",
            "RadarChart": "basic_radar_chart",
            "GaugeChart": "basic_gauge_chart",
            "CandlestickChart": "basic_candlestick_chart",
            "TreemapChart": "treemap_chart",
            "MapChart": "geo_scatter_chart",
            "Chart3D": "bar_3d_chart",
        }
        for wid, factory in expected_presets.items():
            self.assertEqual(manifest_by_id[wid]["previewFactory"], factory)
            self.assertEqual(manifest_by_id[wid]["category"], "charts")
        for wid in ("VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar"):
            self.assertEqual(manifest_by_id[wid]["category"], "drawing")
        moved_expected = {
            "EChartsWidget": ("charts", "charts-widgets"),
            "EChartsWidgetStrict": ("charts", "charts-widgets"),
            "VispyWidget2D": ("drawing", "drawing-canvas"),
            "DrawingView": ("drawing", "drawing-canvas"),
            "LayerPanel": ("drawing", "drawing-scene-panel"),
            "ScenePropertyPanel": ("drawing", "drawing-scene-panel"),
            "ChatConversationView": ("ai", "ai-native-chat"),
            "StreamingChatView": ("ai", "ai-web-chat"),
            "ToolCallCard": ("ai", "ai-cards"),
            "AttachmentChip": ("ai", "ai-attachments"),
            "StreamingMarkdownParser": ("ai", "ai-parsing"),
            "RemoteSearchSelector": ("data", "data-remote-select"),
            "AsyncFormWizard": ("data", "data-async-wizard"),
            "VirtualListView": ("data", "data-grid-virtual"),
            "LazyTreeGridModel": ("data", "data-models"),
            "FilterBuilder": ("data", "data-filter-binding"),
            "ResponsiveWorkspace": ("layout", "layout-responsive"),
            "CompactPane": ("layout", "layout-responsive"),
            "FluentDockHost": ("layout", "layout-responsive"),
            "DocumentTabView": ("navigation", "nav-tabs-pager"),
            "TaskCenter": ("feedback", "feedback-tasks"),
            "LogConsole": ("feedback", "feedback-tasks"),
            "NotificationCenter": ("feedback", "feedback-tasks"),
            "FluentTreeGrid": ("data", "data-grid-virtual"),
        }
        for wid, (cat, sub) in moved_expected.items():
            self.assertEqual((manifest_by_id[wid]["category"], manifest_by_id[wid]["subcategory"]), (cat, sub), wid)

    def test_four_origin_tags_and_fields(self):
        allowed = {"official", "pro", "enhanced", "custom"}
        tag_zh = {"official": "官方", "pro": "PRO", "enhanced": "增强", "custom": "二开"}
        tag_en = {"official": "Official", "pro": "PRO", "enhanced": "Enhanced", "custom": "Custom"}
        seen_origins = set()
        for ia, tags in ((self.zh, tag_zh), (self.en, tag_en)):
            for page, group, w in _all_widgets(ia):
                for field in ("id", "name", "origin", "subcategory", "image", "expectedImage", "tag", "category"):
                    self.assertIn(field, w, f"missing {field} in {w.get('id')}")
                self.assertIn(w["origin"], allowed)
                self.assertEqual(w["tag"], tags[w["origin"]])
                self.assertEqual(w["subcategory"], group["id"])
                self.assertEqual(w["expectedImage"], f"assets/widgets/{w['category']}/{w['id']}.png")
                seen_origins.add(w["origin"])
        self.assertEqual(seen_origins, allowed)
        self.assertTrue(any(w["origin"] == "pro" for _, _, w in _all_widgets(self.zh)))
        ids = [w["id"] for _, _, w in _all_widgets(self.zh)]
        self.assertEqual(len(ids), len(set(ids)), "widget ids must be globally unique")

    def test_no_milestone_leakage_in_user_visible_metadata(self):
        m_re = re.compile(r"\bM\d{1,2}(?:\s*[–—\-/]\s*M?\d{1,2})?\b")
        for ia in (self.zh, self.en):
            for group in ia["nav"]["groups"]:
                self.assertIsNone(m_re.search(group["title"]), group["title"])
                for item in group.get("items", []):
                    self.assertIsNone(m_re.search(item["label"]), item["label"])
                for cat in group.get("categories", []):
                    self.assertIsNone(m_re.search(cat["label"]), cat["label"])
                    for sub in cat.get("subcategories", []):
                        self.assertIsNone(m_re.search(sub["label"]), sub["label"])
            for page in ia["pages"]:
                self.assertIsNone(m_re.search(page["title"]), page["title"])
                for group in page["widgetGroups"]:
                    self.assertIsNone(m_re.search(group["title"]), group["title"])
                    for w in group["widgets"]:
                        self.assertIsNone(m_re.search(w["name"]), w["name"])
        for html_file in sorted((SITE_DIR / "pages").glob("*.html")) + sorted((SITE_DIR / "en" / "pages").glob("*.html")):
            html = html_file.read_text(encoding="utf-8")
            title = re.search(r"<title>(.*?)</title>", html, re.S)
            self.assertIsNotNone(title, html_file.name)
            self.assertIsNone(m_re.search(title.group(1)), f"M code leaked in <title> of {html_file.name}")
            for meta in re.findall(r'<meta (?:name|property)="(?:description|keywords|og:title|og:description|twitter:title|twitter:description)" content="([^"]*)"', html):
                self.assertIsNone(m_re.search(meta), f"M code leaked in SEO metadata of {html_file.name}")
        for name in ("index.html", "en/index.html"):
            html = (SITE_DIR / name).read_text(encoding="utf-8")
            self.assertNotIn("官方控件", html)
            self.assertNotIn("二开控件", html)
            self.assertNotIn("Official Widgets", html)
            self.assertNotIn("Custom Widgets", html)
            for meta in re.findall(r'<title>(.*?)</title>|<meta name="(?:description|keywords)" content="([^"]*)"', html, re.S):
                for part in meta:
                    if part:
                        self.assertIsNone(m_re.search(part), f"M code leaked in {name}")

    def test_slash_merged_entries_split_into_independent_widgets(self):
        names = {}
        for page, group, w in _all_widgets(self.zh):
            self.assertNotIn(" / ", w["name"], f"unsplit merged name: {w['name']}")
            names[w["name"]] = (page["id"], group["id"], w)
        for expected in ("DisplayLabel", "TitleLabel", "BodyLabel", "HyperlinkLabel", "PillPushButton", "PillToolButton", "FluentWindow", "MSFluentWindow", "SplitFluentWindow", "MediaPlayer", "VideoWidget"):
            self.assertIn(expected, names)
        ids = {names[n][2]["id"] for n in ("DisplayLabel", "TitleLabel", "BodyLabel", "HyperlinkLabel")}
        self.assertEqual(len(ids), 4)
        manifest_by_id = {w["id"]: w for w in self.manifest["widgets"]}
        for name in ("DisplayLabel", "TitleLabel", "BodyLabel", "HyperlinkLabel"):
            wid = names[name][2]["id"]
            entry = manifest_by_id[wid]
            self.assertEqual(entry["expectedPath"], f"assets/widgets/appearance/{wid}.png")
            self.assertIn("previewFactory", entry)
            self.assertIn("fallbackImage", entry)

    def test_liber_pages_removed_from_nav_but_features_kept(self):
        liber_ids = {
            "liber-input", "liber-data", "liber-navigation", "liber-command",
            "liber-windows", "liber-layout", "liber-feedback", "liber-icons",
            "liber-drawing", "liber-charts", "liber-ai",
        }
        nav_page_ids = {
            cat["pageId"]
            for g in self.zh["nav"]["groups"]
            for cat in g.get("categories", [])
        }
        self.assertTrue(liber_ids.isdisjoint(nav_page_ids))
        for old_id in liber_ids:
            self.assertIn(old_id, self.zh["legacyRoutes"])
            self.assertTrue((SITE_DIR / "pages" / f"{old_id}.html").exists())
            redirect_html = (SITE_DIR / "pages" / f"{old_id}.html").read_text(encoding="utf-8")
            self.assertIn('http-equiv="refresh"', redirect_html)
        widget_names = {w["name"] for _, _, w in _all_widgets(self.zh)}
        for name in (
            "NumberBox", "UnitSpinBox", "PathPicker", "ChatInput", "FluentDataGrid",
            "PropertyGrid", "FluentForm", "AdaptiveLayout", "ListDetailsView",
            "FluentDockWidget", "StateView", "Skeleton", "ScenePropertyPanel",
        ):
            self.assertIn(name, widget_names, f"liber feature {name} was dropped")

    def test_old_routes_have_legacy_mapping_and_static_pages(self):
        old_pages = (
            "buttons", "selection", "combos", "sliders", "text-inputs", "labels-icons",
            "cards-layout", "windows", "navigation-widgets", "feedback", "flyout-menu",
            "progress", "data-views", "tabs-scroll", "date-time", "dialogs", "settings",
            "material-media", "common-utils", "top-navigation", "drawer-window",
            "hybrid-window", "splitter", "menu-bar", "command-bar", "tool-panel",
            "color-pickers", "vispy", "echarts", "chat-streaming", "chat-native",
            "extra-icons", "data-workspace", "workspace-tools", "ai-conversations",
        )
        valid_page_ids = {p["id"] for p in self.zh["pages"]}
        for old_id in old_pages:
            legacy = self.zh["legacyRoutes"].get(old_id)
            self.assertIsNotNone(legacy, f"missing legacy route for {old_id}")
            self.assertIn(legacy["pageId"], valid_page_ids)
            zh_page = SITE_DIR / "pages" / f"{old_id}.html"
            en_page = SITE_DIR / "en" / "pages" / f"{old_id}.html"
            self.assertTrue(zh_page.exists() and en_page.exists())
            self.assertIn('http-equiv="refresh"', zh_page.read_text(encoding="utf-8"))
            self.assertIn('http-equiv="refresh"', en_page.read_text(encoding="utf-8"))
        self.assertIn("buttons/PushButton", self.zh["legacyWidgetRoutes"])
        self.assertIn("liber-input/number-box", self.zh["legacyWidgetRoutes"])
        app_js = (SITE_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("LEGACY_ROUTES", app_js)
        self.assertIn("LEGACY_WIDGET_ROUTES", app_js)

    def test_zh_en_navigation_and_structure_parity(self):
        def section_shape(ia):
            return [
                (s["id"], [(c["id"], c["pageId"], [sub["id"] for sub in c["subcategories"]]) for c in s["categories"]])
                for s in ia["sections"]
            ]

        self.assertEqual(section_shape(self.zh), section_shape(self.en))
        self.assertEqual(len(self.zh["pages"]), len(self.en["pages"]))
        self.assertEqual(
            [(g["id"], g["kind"], g.get("sectionId")) for g in self.zh["nav"]["groups"]],
            [(g["id"], g["kind"], g.get("sectionId")) for g in self.en["nav"]["groups"]],
        )
        for zh_g, en_g in zip(self.zh["nav"]["groups"], self.en["nav"]["groups"]):
            if zh_g["kind"] == "guide":
                self.assertEqual([i["pageId"] for i in zh_g["items"]], [i["pageId"] for i in en_g["items"]])
            else:
                self.assertEqual(
                    [(c["id"], c["pageId"], [s["id"] for s in c["subcategories"]]) for c in zh_g["categories"]],
                    [(c["id"], c["pageId"], [s["id"] for s in c["subcategories"]]) for c in en_g["categories"]],
                )
        for zh_p, en_p in zip(self.zh["pages"], self.en["pages"]):
            self.assertEqual(zh_p["id"], en_p["id"])
            self.assertEqual(zh_p["filters"], en_p["filters"])
            self.assertEqual(
                [(g["id"], [w["id"] for w in g["widgets"]]) for g in zh_p["widgetGroups"]],
                [(g["id"], [w["id"] for w in g["widgets"]]) for g in en_p["widgetGroups"]],
            )
        self.assertNotEqual(self.zh["pages"][0]["title"], self.en["pages"][0]["title"])

    def test_category_filter_bar_and_tag_rendering_in_app(self):
        zh_app = (SITE_DIR / "app.js").read_text(encoding="utf-8")
        for token in ("data-origin-filter", "data-origin", "filter-btn", "全部", "官方", "PRO", "增强", "二开", "filter-bar"):
            self.assertIn(token, zh_app)
        en_app = (SITE_DIR / "app.en.js").read_text(encoding="utf-8")
        for token in ("data-origin-filter", "data-origin", "filter-btn", "All", "Official", "PRO", "Enhanced", "Custom", "filter-bar"):
            self.assertIn(token, en_app)
        for page in self.zh["pages"]:
            self.assertEqual(page["filters"], ["all", "official", "pro", "enhanced", "custom"])
        zh_index = (SITE_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="data-ia.js"', zh_index)
        self.assertIn('data-top-group="basic"', zh_index)
        self.assertIn('data-top-group="material"', zh_index)
        self.assertIn('data-top-group="engineering"', zh_index)
        en_index = (SITE_DIR / "en" / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="../data-ia.en.js"', en_index)

    def test_static_pages_generated_for_new_ia_and_legacy_redirects(self):
        for page in self.zh["pages"]:
            zh_page = SITE_DIR / "pages" / f"{page['id']}.html"
            en_page = SITE_DIR / "en" / "pages" / f"{page['id']}.html"
            self.assertTrue(zh_page.exists(), zh_page)
            self.assertTrue(en_page.exists(), en_page)
            zh_html = zh_page.read_text(encoding="utf-8")
            self.assertIn(f"<title>{page['title']} |", zh_html)
            for group in page["widgetGroups"]:
                self.assertIn(f'id="{group["id"]}"', zh_html)
        input_html = (SITE_DIR / "pages" / "basic-input.html").read_text(encoding="utf-8")
        self.assertIn("seo-tag", input_html)
        self.assertIn("官方", input_html)
        self.assertIn("二开", input_html)
        self.assertIn("PRO", input_html)
        sitemap = (SITE_DIR / "sitemap.xml").read_text(encoding="utf-8")
        for pid in ("basic-input", "materials", "engineering-data", "liber-input"):
            self.assertIn(f"pages/{pid}.html", sitemap)

    def test_screenshot_manifest_handoff(self):
        manifest = self.manifest
        self.assertEqual(manifest["widgetCount"], len(manifest["widgets"]))
        zh_widgets = {w["id"]: w for _, _, w in _all_widgets(self.zh)}
        self.assertEqual(set(zh_widgets), {w["id"] for w in manifest["widgets"]})
        for entry in manifest["widgets"]:
            for field in ("id", "name", "subcategory", "origin", "expectedPath", "previewFactory", "fallbackImage"):
                self.assertIn(field, entry)
            self.assertIn(entry["origin"], ("official", "pro", "enhanced", "custom"))
            self.assertEqual(entry["expectedPath"], f"assets/widgets/{entry['category']}/{entry['id']}.png")
            self.assertTrue(entry["expectedPath"].endswith(".png"))
            if entry["fallbackImage"]:
                self.assertTrue((SITE_DIR / entry["fallbackImage"]).exists(), entry["fallbackImage"])
        self.assertTrue((SITE_DIR / "assets" / "btn-push.png").exists())
        self.assertTrue((SITE_DIR / "assets" / "widgets" / "liber-input" / "number-box.png").exists())

    def test_ia_data_builder_is_idempotent_and_committed(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        with tempfile.TemporaryDirectory(prefix="pages_ia_") as tmp:
            tmp_site = Path(tmp) / "site"
            shutil.copytree(SITE_DIR, tmp_site)
            for name in (
                "data-official.js", "data-official.en.js",
                "data-custom.js", "data-custom.en.js",
                "data-liber.js", "data-liber.en.js",
                "data-guides.js", "data-guides.en.js",
            ):
                if not (tmp_site / name).exists():
                    self.skipTest(f"missing legacy source {name}")
            res = subprocess.run(
                [node, str(tmp_site / "scripts" / "build_ia_data.mjs")],
                cwd=str(tmp_site),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            for rel in ("data-ia.js", "data-ia.en.js", "widget-screenshot-manifest.json"):
                self.assertEqual(
                    (SITE_DIR / rel).read_text(encoding="utf-8").replace("\r\n", "\n"),
                    (tmp_site / rel).read_text(encoding="utf-8").replace("\r\n", "\n"),
                    f"committed {rel} differs from build_ia_data.mjs output",
                )


if __name__ == "__main__":
    unittest.main()
