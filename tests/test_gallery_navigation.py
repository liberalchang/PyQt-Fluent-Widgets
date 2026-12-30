# coding:utf-8
"""Tests for Liber Gallery G1/G2 functional navigation index and selection logic."""

from __future__ import annotations

import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.liber_gallery import dev_metadata
from examples.liber_gallery import gallery_navigation as nav
from examples.liber_gallery import gallery_selection as sel
from examples.liber_gallery.catalog import ALL_ENTRIES, CATALOG, OFFICIAL_DEMOS


def _sample_child_spec(
    target_key: str,
    display_name: str,
    *,
    aliases: list[str] | None = None,
    code: str | None = None,
    summary: str | None = None,
    module: str = "fluentkit.components.widgets.line_edit",
    import_path: str | None = None,
    signature: str | None = None,
    methods: str = "setText(s), text()",
    signals: str = "textChanged(str)",
    **extra,
) -> dict:
    spec = {
        "targetKey": target_key,
        "displayName": display_name,
        "aliases": list(aliases) if isinstance(aliases, (list, tuple)) else ([] if aliases is None else aliases),
        "code": code if code is not None else f"from fluentkit import {display_name}\nw = {display_name}()\n",
        "summary": summary if summary is not None else f"{display_name} 示例",
        "module": module,
        "importPath": import_path if import_path is not None else f"from fluentkit import {display_name}",
        "signature": signature if signature is not None else f"{display_name}(parent=None)",
        "methods": methods,
        "signals": signals,
    }
    spec.update(extra)
    return spec


def _make_overlay_specs() -> tuple[dict, dict]:
    official_specs = {
        "official-text": [
            _sample_child_spec(
                "spin-box",
                "SpinBox",
                aliases=["整数微调框"],
                module="fluentkit.components.widgets.spin_box",
                summary="整数微调输入框",
            ),
            _sample_child_spec(
                "line-edit",
                "LineEdit",
                aliases=["单行输入框", "文本框"],
                summary="单行文本输入框",
            ),
            _sample_child_spec(
                "search-line-edit",
                "SearchLineEdit",
                aliases=["搜索框"],
                summary="带搜索按钮的单行输入框",
            ),
            _sample_child_spec(
                "password-line-edit",
                "PasswordLineEdit",
                aliases=["密码输入框"],
                summary="密码输入框",
            ),
        ],
        "official-menus": [
            _sample_child_spec(
                "command-bar",
                "CommandBar",
                aliases=["官方命令栏"],
                module="fluentkit.components.widgets.command_bar",
                summary="官方命令栏演示",
            ),
            _sample_child_spec(
                "round-menu",
                "RoundMenu",
                aliases=["圆角菜单"],
                module="fluentkit.components.widgets.menu",
                summary="圆角弹出菜单",
            ),
        ],
        "official-supplement": [
            _sample_child_spec(
                "model-combo-box",
                "ModelComboBox",
                aliases=["模型下拉框"],
                typeId="input",
                summary="绑定模型的下拉框",
            ),
            _sample_child_spec(
                "header-card-widget",
                "HeaderCardWidget",
                aliases=["标题卡片"],
                typeId="cards",
                module="fluentkit.components.widgets.card_widget",
                summary="带标题栏的卡片容器",
            ),
            _sample_child_spec(
                "adaptive-flow-layout",
                "AdaptiveFlowLayout",
                aliases=["自适应流式布局"],
                typeId="layout",
                module="fluentkit.components.layout.flow_layout",
                summary="自适应流式换行布局",
            ),
        ],
    }
    custom_specs = {
        "enhanced-inputs": [
            _sample_child_spec(
                "label-line-edit",
                "LabelLineEdit",
                aliases=["带标签输入框"],
                summary="前后缀标签输入框",
            ),
            _sample_child_spec(
                "clickable-slider",
                "ClickableSlider",
                aliases=["点击滑动条"],
                module="fluentkit.components.widgets.slider",
                summary="支持点击跳转的滑动条",
            ),
        ],
        "fluent-dock-widget": [
            {"targetKey": "", "displayName": "FluentDockWidget"},
            _sample_child_spec(
                "dock-layout-preset",
                "DockLayoutPreset",
                aliases=["停靠布局预设"],
                module="fluentkit.components.layout.dock_widget",
                summary="M14 停靠布局预设示例",
            ),
        ],
    }
    return official_specs, custom_specs


class TestGalleryNavigationPure(unittest.TestCase):
    def test_pure_python_import_without_qt_heavy_deps_or_git(self):
        code = (
            "import sys\n"
            "from examples.liber_gallery import gallery_navigation, gallery_selection\n"
            "assert len(gallery_navigation.TYPES) == 13\n"
            "assert len(gallery_navigation.ITEMS) >= 53\n"
            "st = gallery_selection.select_state()\n"
            "assert st['counts']['ALL'] == len(gallery_navigation.ITEMS)\n"
            "for mod in ('PySide6', 'numpy', 'vispy', 'scipy', 'OpenGL'):\n"
            "    assert mod not in sys.modules, f'unexpected import: {mod}'\n"
            "print('PURE_NAV_OK')\n"
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT)
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("PURE_NAV_OK", proc.stdout)

        for rel in ("examples/liber_gallery/gallery_navigation.py", "examples/liber_gallery/gallery_selection.py"):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            for forbidden in ("subprocess", "os.walk", ".glob(", ".rglob(", "PySide6"):
                self.assertNotIn(forbidden, src, f"{rel} must not use {forbidden}")

    def test_types_and_full_53_entry_coverage(self):
        self.assertIs(nav.TYPES, dev_metadata.FUNCTIONAL_TYPES)
        self.assertEqual(len(nav.TYPES), 13)
        type_ids = {t["id"] for t in nav.TYPES}
        labels = {t["label"] for t in nav.TYPES}
        for origin_id in ("official", "enhanced", "custom"):
            self.assertNotIn(origin_id, type_ids)
        for origin_label in ("官方控件", "增强控件", "二开控件"):
            self.assertNotIn(origin_label, labels)

        self.assertEqual(nav.validate_navigation(), [])
        self.assertEqual(len(nav.ITEMS), len(nav.BY_ID))
        self.assertEqual(len({item["itemId"] for item in nav.ITEMS}), len(nav.ITEMS))

        all_entry_ids = [e["id"] for e in ALL_ENTRIES]
        covered_order = list(dict.fromkeys(item["entryId"] for item in nav.ITEMS))
        self.assertEqual(covered_order, all_entry_ids)
        self.assertEqual(len(covered_order), 53)

        required_fields = (
            "entryId",
            "itemId",
            "typeId",
            "displayName",
            "kind",
            "aliases",
            "targetKey",
            "snippetKey",
            "origin",
            "categoryId",
            "previewFactory",
            "code",
            "summary",
            "module",
            "importPath",
            "signature",
            "methods",
            "signals",
        )
        for item in nav.ITEMS:
            self.assertIs(nav.BY_ID[item["itemId"]], item)
            for field in required_fields:
                self.assertIn(field, item, f"{item['itemId']} missing {field}")
            self.assertIn(item["typeId"], type_ids)
            self.assertIn(item["origin"], nav.VALID_ORIGINS)
            self.assertIn(item["kind"], nav.VALID_KINDS)
            self.assertIsInstance(item["aliases"], list)
            self.assertTrue(all(isinstance(a, str) for a in item["aliases"]))
            tree = ast.parse(item["code"], filename=f"<{item['itemId']}>")
            self.assertTrue(
                any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(tree)),
                f"{item['itemId']} code missing import",
            )

        self.assertEqual(
            sel.origin_counts(by_entry=True),
            {"official": len(OFFICIAL_DEMOS), "enhanced": 5, "custom": 31},
        )
        self.assertEqual(len(CATALOG) + len(OFFICIAL_DEMOS), 53)

    def test_cross_matrix_counts_and_filter_invariants(self):
        origins = ("ALL", "official", "enhanced", "custom")
        type_ids = ("ALL", *[t["id"] for t in nav.TYPES])
        for origin in origins:
            all_state = sel.select_state(type_id="ALL", origin=origin)
            self.assertEqual(set(all_state.keys()), {"visible", "counts", "selected"})
            self.assertEqual(all_state["counts"]["ALL"], len(all_state["visible"]))
            self.assertEqual(
                all_state["counts"]["ALL"],
                sum(all_state["counts"][t["id"]] for t in nav.TYPES),
            )
            for tid in type_ids:
                st = sel.select_state(type_id=tid, origin=origin)
                self.assertEqual(st["counts"], all_state["counts"])
                self.assertEqual(len(st["visible"]), st["counts"][tid])
                if st["visible"]:
                    self.assertIn(st["selected"], st["visible"])
                else:
                    self.assertEqual(st["selected"], "")
                for iid in st["visible"]:
                    item = nav.BY_ID[iid]
                    if tid != "ALL":
                        self.assertEqual(item["typeId"], tid)
                    if origin != "ALL":
                        self.assertEqual(item["origin"], origin)
                self.assertEqual(
                    sum(sel.origin_counts(st["visible"], by_entry=False).values()),
                    len(st["visible"]),
                )


class TestGallerySplitSpecsValidation(unittest.TestCase):
    def test_build_with_split_specs_supplement_and_parent_reuse(self):
        official_specs, custom_specs = _make_overlay_specs()
        items, by_id = nav.build_navigation(
            ALL_ENTRIES,
            official_specs=official_specs,
            custom_specs=custom_specs,
            strict=True,
        )

        # Parent entry count remains 53 (17 / 5 / 31); control item count grows.
        self.assertEqual(sel.origin_counts(by_entry=True, items=items), {"official": 17, "enhanced": 5, "custom": 31})
        self.assertGreater(len(items), 53)
        self.assertEqual(len(items), len(by_id))

        # Order follows ALL_ENTRIES and SPECS order (spin-box before line-edit!).
        text_items = [it["itemId"] for it in items if it["entryId"] == "official-text"]
        self.assertEqual(
            text_items,
            [
                "official-text/spin-box",
                "official-text/line-edit",
                "official-text/search-line-edit",
                "official-text/password-line-edit",
            ],
        )

        # Cross-category supplement splits honor typeId override & retain parent origin.
        self.assertEqual(by_id["official-supplement/header-card-widget"]["typeId"], "cards")
        self.assertEqual(by_id["official-supplement/model-combo-box"]["typeId"], "input")
        self.assertEqual(by_id["official-supplement/adaptive-flow-layout"]["typeId"], "layout")
        for key in ("header-card-widget", "model-combo-box", "adaptive-flow-layout"):
            it = by_id[f"official-supplement/{key}"]
            self.assertEqual(it["origin"], "official")
            self.assertEqual(it["kind"], "control")
            self.assertEqual(it["snippetKey"], key)
            self.assertEqual(it["keywords"], "")  # Must not inherit parent aggregate keywords

        # Parent reuse row (M14-16 extension pattern) preserves itemId=entryId and targetKey=''.
        dock_items = [it for it in items if it["entryId"] == "fluent-dock-widget"]
        self.assertEqual([it["itemId"] for it in dock_items], ["fluent-dock-widget", "fluent-dock-widget/dock-layout-preset"])
        self.assertEqual(dock_items[0]["targetKey"], "")
        self.assertEqual(dock_items[0]["previewFactory"], "fluent_dock_widget")
        self.assertEqual(dock_items[1]["targetKey"], "dock-layout-preset")
        self.assertEqual(dock_items[1]["origin"], "custom")

        # Validate counts match control-item counts (not parent entry counts).
        st = sel.select_state(type_id="ALL", origin="ALL", items=items)
        self.assertEqual(st["counts"]["ALL"], len(items))
        self.assertEqual(sum(st["counts"][t["id"]] for t in nav.TYPES), len(items))

    def test_strict_validation_rejects_invalid_specs(self):
        cases = [
            ("orphan entryId", {"no-such-entry": [_sample_child_spec("x", "X")]}, None, "unknown entryId"),
            ("non-official in official_specs", {"number-box": [_sample_child_spec("x", "X")]}, None, "custom_items.py"),
            ("official in custom_specs", None, {"official-text": [_sample_child_spec("x", "X")]}, "official_items.py"),
            ("empty spec list", {"official-text": []}, None, "non-empty list"),
            ("bad targetKey uppercase", {"official-text": [_sample_child_spec("LineEdit", "LineEdit")]}, None, "targetKey"),
            ("bad targetKey underscore", {"official-text": [_sample_child_spec("line_edit", "LineEdit")]}, None, "targetKey"),
            (
                "duplicate targetKey",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit"), _sample_child_spec("line-edit", "LineEdit")]},
                None,
                "duplicate itemId",
            ),
            (
                "duplicate empty targetKey",
                None,
                {"fluent-dock-widget": [{"targetKey": "", "displayName": "A"}, {"targetKey": "", "displayName": "B"}]},
                "duplicate itemId",
            ),
            (
                "missing summary",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", summary="")]},
                None,
                "summary",
            ),
            (
                "non-str methods",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", methods=["a"])]},
                None,
                "methods",
            ),
            (
                "bad aliases type",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", aliases="单行输入框")]},
                None,
                "aliases",
            ),
            (
                "bad alias element",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", aliases=["ok", 123])]},
                None,
                "aliases",
            ),
            (
                "syntax error in code",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", code="from fluentkit import LineEdit\ndef (")]},
                None,
                "syntax error",
            ),
            (
                "code missing import",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", code="x = 1 + 2\n")]},
                None,
                "import statement",
            ),
            (
                "supplement missing typeId",
                {"official-supplement": [_sample_child_spec("header-card-widget", "HeaderCardWidget")]},
                None,
                "must explicitly specify 'typeId'",
            ),
            (
                "invalid typeId",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", typeId="official")]},
                None,
                "invalid typeId",
            ),
            (
                "invalid kind",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", kind="page")]},
                None,
                "invalid kind",
            ),
            (
                "override origin forbidden",
                {"official-text": [_sample_child_spec("line-edit", "LineEdit", origin="custom")]},
                None,
                "cannot override parent origin",
            ),
        ]

        for name, off_specs, cus_specs, expected_msg in cases:
            with self.subTest(case=name):
                with self.assertRaises(ValueError) as ctx:
                    nav.build_navigation(
                        ALL_ENTRIES,
                        official_specs=off_specs,
                        custom_specs=cus_specs,
                        strict=True,
                    )
                self.assertIn(expected_msg, str(ctx.exception))


class TestGallerySelectionBehavior(unittest.TestCase):
    def setUp(self):
        off, cus = _make_overlay_specs()
        self.items, self.by_id = nav.build_navigation(
            ALL_ENTRIES,
            official_specs=off,
            custom_specs=cus,
            strict=True,
        )

    def test_exact_match_priority_case_whitespace_and_duplicate_names(self):
        # Exact class name beats prefix/substring matches regardless of case/whitespace.
        st = sel.select_state(type_id="input", origin="ALL", query="  lInEeDiT  ", items=self.items)
        self.assertEqual(st["visible"][0], "official-text/line-edit")
        self.assertIn("enhanced-inputs/label-line-edit", st["visible"])
        self.assertIn("official-text/search-line-edit", st["visible"])
        self.assertIn("official-text/password-line-edit", st["visible"])
        # Sibling isolation: SpinBox from the same official-text parent must NOT match!
        self.assertNotIn("official-text/spin-box", st["visible"])

        # Duplicate displayName across origins: both CommandBar entries remain visible (official first).
        cb_st = sel.select_state(type_id="command", origin="ALL", query="CommandBar", items=self.items)
        self.assertEqual(cb_st["visible"][:2], ["official-menus/command-bar", "command-bar"])
        self.assertEqual(self.by_id[cb_st["visible"][0]]["origin"], "official")
        self.assertEqual(self.by_id[cb_st["visible"][1]]["origin"], "enhanced")

        # Multi-whitespace / Chinese alias search: exact alias ranks before summary substring.
        zh_st = sel.select_state(type_id="ALL", origin="ALL", query="  单行输入框 ", items=self.items)
        self.assertEqual(zh_st["visible"][0], "official-text/line-edit")
        self.assertNotIn("official-text/spin-box", zh_st["visible"])

        # Same parent isolation on aggregate parent keywords: SpinBox matches first; siblings do NOT leak.
        spin_st = sel.select_state(type_id="input", origin="ALL", query="spinbox", items=self.items)
        self.assertEqual(spin_st["visible"][0], "official-text/spin-box")
        for sibling in (
            "official-text/line-edit",
            "official-text/search-line-edit",
            "official-text/password-line-edit",
        ):
            self.assertNotIn(sibling, spin_st["visible"])

        card_zh = sel.select_state(type_id="cards", origin="ALL", query="标题卡片", items=self.items)
        self.assertEqual(card_zh["visible"], ["official-supplement/header-card-widget"])

        # Case-insensitive ALL normalization and unknown type_id empty result.
        all_lower = sel.select_state(type_id=" all ", origin="", query="  \t ", items=self.items)
        self.assertEqual(all_lower["counts"]["ALL"], len(self.items))
        self.assertEqual(len(all_lower["visible"]), len(self.items))
        bad_type = sel.select_state(type_id="no-such-type", origin="ALL", items=self.items)
        self.assertEqual(bad_type["visible"], [])
        self.assertEqual(bad_type["selected"], "")
        self.assertEqual(bad_type["counts"]["ALL"], len(self.items))

    def test_composite_placed_at_end_of_category(self):
        data_st = sel.select_state(type_id="data", origin="ALL", items=self.items)
        self.assertEqual(data_st["visible"][-1], "file-manager-page")
        drawing_st = sel.select_state(type_id="drawing", origin="ALL", items=self.items)
        self.assertEqual(drawing_st["visible"][-1], "scene-viewer-page")

    def test_cross_category_empty_state_and_scope_recovery(self):
        empty_st = sel.select_state(type_id="layout", origin="ALL", query="HeaderCardWidget", items=self.items)
        self.assertEqual(empty_st["visible"], [])
        self.assertEqual(empty_st["selected"], "")
        self.assertEqual(empty_st["counts"]["layout"], 0)
        self.assertEqual(empty_st["counts"]["cards"], 1)
        self.assertEqual(empty_st["counts"]["ALL"], 1)

        all_st = sel.select_state(type_id="ALL", origin="ALL", query="HeaderCardWidget", items=self.items)
        self.assertEqual(all_st["visible"], ["official-supplement/header-card-widget"])
        self.assertEqual(all_st["selected"], "official-supplement/header-card-widget")

    def test_selection_priority_and_recent_recovery(self):
        recent = {"input": "number-box", "cards": "official-supplement/header-card-widget"}
        recent_snapshot = dict(recent)

        # 1. preferred_id wins over current_id and recent.
        st1 = sel.select_state(
            type_id="input",
            current_id="unit-spin-box",
            recent=recent,
            preferred_id="official-text/line-edit",
            items=self.items,
        )
        self.assertEqual(st1["selected"], "official-text/line-edit")

        # 2. Invalid/invisible preferred_id falls back to visible current_id.
        st2 = sel.select_state(
            type_id="input",
            current_id="unit-spin-box",
            recent=recent,
            preferred_id="official-supplement/header-card-widget",
            items=self.items,
        )
        self.assertEqual(st2["selected"], "unit-spin-box")

        # 3. Invisible current_id falls back to visible recent[type_id].
        st3 = sel.select_state(
            type_id="input",
            current_id="official-supplement/header-card-widget",
            recent=recent,
            items=self.items,
        )
        self.assertEqual(st3["selected"], "number-box")

        # 4. Invisible recent falls back to visible[0].
        st4 = sel.select_state(
            type_id="input",
            origin="official",
            current_id="number-box",
            recent=recent,
            items=self.items,
        )
        self.assertEqual(st4["selected"], st4["visible"][0])
        self.assertEqual(self.by_id[st4["selected"]]["origin"], "official")

        # recent input MUST NOT be mutated.
        self.assertEqual(recent, recent_snapshot)

        updated = sel.next_recent(recent, "input", "official-text/line-edit")
        self.assertEqual(updated["input"], "official-text/line-edit")
        self.assertEqual(recent["input"], "number-box")

    def test_select_entry_uses_original_items_order_and_visible_entry_ids(self):
        # In sorted order, line-edit < password-line-edit < search-line-edit < spin-box,
        # but in SPECS order spin-box is FIRST (default)!
        st = sel.select_state(type_id="input", origin="official", items=self.items)
        self.assertLess(st["visible"].index("official-text/line-edit"), st["visible"].index("official-text/spin-box"))
        self.assertEqual(sel.resolve_entry_item("official-text", st["visible"], items=self.items), "official-text/spin-box")

        # When spin-box is filtered out, resolve_entry_item picks next visible sibling by ITEMS order (line-edit).
        filtered = sel.select_state(type_id="input", origin="official", query="LineEdit", items=self.items)
        self.assertEqual(
            sel.resolve_entry_item("official-text", filtered["visible"], items=self.items),
            "official-text/line-edit",
        )

        # When parent is filtered out or unknown, returns "" (no silent filter mutation).
        self.assertEqual(sel.resolve_entry_item("official-text", ["number-box"], items=self.items), "")
        self.assertEqual(sel.resolve_entry_item("unknown-entry", st["visible"], items=self.items), "")

        # visible_entry_ids deduplicates parent entries in visible order.
        deduped = sel.visible_entry_ids(
            [
                "official-text/line-edit",
                "number-box",
                "official-text/spin-box",
                "official-supplement/model-combo-box",
            ],
            items=self.items,
        )
        self.assertEqual(deduped, ["official-text", "number-box", "official-supplement"])


class TestTempOverlayIntegration(unittest.TestCase):
    def test_auto_loads_official_and_custom_items_in_temp_overlay(self):
        off_specs, cus_specs = _make_overlay_specs()
        with tempfile.TemporaryDirectory(prefix="gg_nav_overlay_") as tmp:
            dst_pkg = Path(tmp) / "examples" / "liber_gallery"
            shutil.copytree(REPO_ROOT / "examples" / "liber_gallery", dst_pkg)
            (Path(tmp) / "examples" / "__init__.py").write_text("", encoding="utf-8")
            (dst_pkg / "official_items.py").write_text(f"SPECS = {off_specs!r}\n", encoding="utf-8")
            (dst_pkg / "custom_items.py").write_text(f"SPECS = {cus_specs!r}\n", encoding="utf-8")

            code = (
                "from examples.liber_gallery import gallery_navigation as nav, gallery_selection as sel\n"
                "assert 'official-text' in nav.OFFICIAL_SPECS\n"
                "assert 'enhanced-inputs' in nav.CUSTOM_SPECS\n"
                "assert 'official-text/line-edit' in nav.BY_ID\n"
                "assert 'fluent-dock-widget' in nav.BY_ID\n"
                "assert 'fluent-dock-widget/dock-layout-preset' in nav.BY_ID\n"
                "assert sel.origin_counts(by_entry=True) == {'official': 17, 'enhanced': 5, 'custom': 31}\n"
                "st = sel.select_state(type_id='cards', origin='official')\n"
                "assert 'official-supplement/header-card-widget' in st['visible']\n"
                "assert nav.validate_navigation() == []\n"
                "print('OVERLAY_OK')\n"
            )
            env = os.environ.copy()
            env["PYTHONPATH"] = tmp
            proc = subprocess.run(
                [sys.executable, "-B", "-c", code],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertIn("OVERLAY_OK", proc.stdout)

            # Corrupt official_items.py must raise instead of silently falling back.
            (dst_pkg / "official_items.py").write_text("import nonexistent_dep_xyz\nSPECS = {}\n", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, "-B", "-c", "import examples.liber_gallery.gallery_navigation"],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("nonexistent_dep_xyz", bad.stderr)


class TestAdaptiveNavWindows(unittest.TestCase):
    """Consolidated regressions for the 4 adaptive-navigation sidebar windows."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from fluentkit import (
            FilledFluentWindow,
            FilledMSFluentWindow,
            FilledSplitFluentWindow,
            FluentMainWindow,
            FluentWindow,
            GuideWindow,
            MSFluentWindow,
            SplitFluentWindow,
            TopNavigationFluentWindow,
        )

        cls.app = QApplication.instance() or QApplication(sys.argv[:1])
        cls.adaptive_entries = (
            ("official-windows/fluent-window", FluentWindow, "启动 FluentWindow", "win"),
            ("official-windows/split-fluent-window", SplitFluentWindow, "启动 SplitFluentWindow", "win"),
            ("drawer-window/filled-fluent-window", FilledFluentWindow, "打开预览", "widget"),
            ("drawer-window/filled-split-fluent-window", FilledSplitFluentWindow, "打开预览", "widget"),
        )
        cls.unaffected_entries = (
            ("official-windows/ms-fluent-window", MSFluentWindow, "启动 MSFluentWindow"),
            ("drawer-window/filled-msfluent-window", FilledMSFluentWindow, "打开预览"),
            ("drawer-window/guide-window", GuideWindow, "打开预览"),
            ("drawer-window/fluent-main-window", FluentMainWindow, "打开预览"),
            ("top-navigation-window", TopNavigationFluentWindow, "启动独立 TopNavigationFluentWindow 示例"),
        )
        cls.adaptive_params = (
            "autoResizeNavigation",
            "autoExpandWidth",
            "autoDetectContentMinimumWidth",
        )

    @staticmethod
    def _flush():
        from PySide6.QtCore import QCoreApplication, QEvent

        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        if TestAdaptiveNavWindows.app is not None:
            TestAdaptiveNavWindows.app.processEvents()

    @classmethod
    def _wait_until(cls, predicate, timeout_ms: int = 800, step_ms: int = 20):
        from PySide6.QtTest import QTest

        elapsed = 0
        while not predicate() and elapsed < timeout_ms:
            QTest.qWait(step_ms)
            cls._flush()
            elapsed += step_ms
        cls._flush()
        return bool(predicate())

    @staticmethod
    def _find_button(container, text: str):
        from PySide6.QtWidgets import QAbstractButton

        return next((b for b in container.findChildren(QAbstractButton) if b.text() == text), None)

    def _launch_one(self, trigger_btn, cls):
        before = set(self.app.topLevelWidgets())
        trigger_btn.click()
        self._flush()
        opened = [w for w in set(self.app.topLevelWidgets()) - before if isinstance(w, cls)]
        self.assertEqual(len(opened), 1)
        return opened[0]

    def _assert_adaptive_interactions(self, win, cls, check_multi_open_btn=None):
        from PySide6.QtCore import Qt
        from shiboken6 import isValid
        from fluentkit import LineEdit, NavigationDisplayMode, PushButton, Slider, SwitchButton

        self.assertIsInstance(win, cls)
        self.assertTrue(win.testAttribute(Qt.WA_DeleteOnClose))
        nav = win.navigationInterface
        self.assertTrue(nav.isAutoExpandWidthEnabled())
        self.assertTrue(nav.isAutoResizeEnabled())
        self.assertTrue(nav.isAutoDetectContentMinimumWidthEnabled())

        sw_expand = win.findChild(SwitchButton, "autoExpandSwitch")
        sw_resize = win.findChild(SwitchButton, "autoResizeSwitch")
        sw_detect = win.findChild(SwitchButton, "autoDetectSwitch")
        short_btn = win.findChild(PushButton, "shortNavTextBtn")
        long_btn = win.findChild(PushButton, "longNavTextBtn")
        cmin_slider = win.findChild(Slider, "contentMinWidthSlider")
        self.assertIsNotNone(win.findChild(LineEdit, "navTextEdit"))
        for sw in (sw_expand, sw_resize, sw_detect):
            self.assertIsNotNone(sw)
            self.assertTrue(sw.isChecked())

        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.EXPAND))

        # Two switchable pages
        self.assertGreaterEqual(win.stackedWidget.count(), 2)
        overview, detail = win.stackedWidget.widget(0), win.stackedWidget.widget(1)
        win.switchTo(detail)
        self._flush()
        self.assertIs(win.stackedWidget.currentWidget(), detail)
        win.findChild(PushButton, "backToOverviewBtn").click()
        self.assertTrue(self._wait_until(lambda: win.stackedWidget.currentWidget() is overview))

        # Nav text change + autoExpand switch
        short_btn.click()
        self._flush()
        short_w = nav.effectiveExpandWidth()
        long_btn.click()
        self.assertTrue(self._wait_until(lambda: nav.effectiveExpandWidth() > short_w))
        long_w = nav.effectiveExpandWidth()

        sw_expand.setChecked(False)
        self._flush()
        self.assertFalse(nav.isAutoExpandWidthEnabled())
        short_btn.click()
        self._flush()
        self.assertEqual(nav.effectiveExpandWidth(), long_w)
        sw_expand.setChecked(True)
        self.assertTrue(self._wait_until(lambda: nav.effectiveExpandWidth() == short_w))

        # Content-aware minimum width + autoDetect switch
        base_range = nav.getAutoResizeRange()
        cmin_slider.setValue(760)
        self.assertTrue(self._wait_until(lambda: nav.getAutoResizeRange()[0] > base_range[0]))
        raised_range = nav.getAutoResizeRange()
        self.assertGreater(raised_range[1], base_range[1])
        from PySide6.QtWidgets import QLabel
        feedback = win.findChild(QLabel, "adaptiveNavRangeValue")
        self.assertTrue(self._wait_until(lambda: all(str(v) in feedback.text() for v in raised_range)))

        sw_detect.setChecked(False)
        self.assertTrue(self._wait_until(lambda: nav.getAutoResizeRange() == base_range))
        sw_detect.setChecked(True)
        self.assertTrue(self._wait_until(lambda: nav.getAutoResizeRange() == raised_range))

        # Narrow COMPACT -> extreme 300px zero horizontal overflow -> MENU overlay -> wide EXPAND
        cmin_slider.setValue(300)
        self.assertTrue(self._wait_until(lambda: overview.minimumWidth() == 300 and win.minimumWidth() <= 560))
        win.resize(560, 620)
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.COMPACT))

        win.resize(348, 620)
        self.assertTrue(self._wait_until(lambda: win.width() <= 360))
        self.assertEqual(overview.horizontalScrollBar().maximum(), 0)
        sw_right = sw_expand.mapTo(overview.viewport(), sw_expand.rect().topRight()).x()
        self.assertLessEqual(sw_right, overview.viewport().width())

        win.resize(560, 620)
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.COMPACT))
        nav.toggle()
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.MENU))

        win.resize(960, 620)
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.EXPAND))

        # With autoResize OFF: single-threshold collapse still happens on narrow,
        # widening back does NOT auto-expand, and re-enabling autoResize expands again.
        sw_resize.setChecked(False)
        self._flush()
        self.assertFalse(nav.isAutoResizeEnabled())
        win.resize(560, 620)
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.COMPACT))
        win.resize(960, 620)
        self._flush()
        self.assertEqual(nav.panel.displayMode, NavigationDisplayMode.COMPACT)
        sw_resize.setChecked(True)
        self.assertTrue(self._wait_until(lambda: nav.panel.displayMode == NavigationDisplayMode.EXPAND))

        # Optional multi-open routeKey uniqueness check
        if check_multi_open_btn is not None:
            win2 = self._launch_one(check_multi_open_btn, cls)
            self.assertNotEqual(overview.objectName(), win2.stackedWidget.widget(0).objectName())
            self.assertNotEqual(detail.objectName(), win2.stackedWidget.widget(1).objectName())
            win2.close()
            self.assertTrue(self._wait_until(lambda: not isValid(win2)))

    def test_four_sidebar_windows_entrypoints_lifecycle_and_unaffected(self):
        from PySide6.QtCore import Qt
        from shiboken6 import isValid
        from examples.liber_gallery.gallery_window import LiberGalleryWindow
        from examples.liber_gallery.previews import create_preview_widget
        from fluentkit import FluentWindow, MSFluentWindow, SplitFluentWindow

        # Library constructor defaults remain False
        for _iid, cls, _btn, _var in self.adaptive_entries:
            raw = cls()
            try:
                self.assertFalse(raw.navigationInterface.isAutoExpandWidthEnabled())
                self.assertFalse(raw.navigationInterface.isAutoResizeEnabled())
                self.assertFalse(raw.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
            finally:
                raw.close()
                raw.deleteLater()
        self._flush()

        gallery = LiberGalleryWindow(cacheMode="none")
        try:
            for item_id, cls, btn_text, _var in self.adaptive_entries:
                with self.subTest(entrypoint=item_id):
                    self.assertTrue(gallery.selectItem(item_id))
                    self._flush()
                    btn = self._find_button(gallery.currentPreview(), btn_text)
                    self.assertIsNotNone(btn)

                    win = self._launch_one(btn, cls)
                    multi_btn = btn if item_id.startswith("official-windows/") else None
                    self._assert_adaptive_interactions(win, cls, check_multi_open_btn=multi_btn)

                    # Close (X) destroys via WA_DeleteOnClose, then reopen cleanly
                    win.close()
                    self.assertTrue(self._wait_until(lambda: not isValid(win)))
                    win_reopen = self._launch_one(btn, cls)

                    # Switching away under cacheMode='none' disposes preview and cleans up window
                    self.assertTrue(gallery.selectItem("number-box"))
                    self.assertTrue(self._wait_until(lambda: not (isValid(win_reopen) and win_reopen.isVisible())))

            # Non-applicable window classes launch cleanly and stay unaffected
            for item_id, cls, btn_text in self.unaffected_entries:
                with self.subTest(unaffected=item_id):
                    meta = nav.BY_ID[item_id]
                    for param in self.adaptive_params:
                        self.assertNotIn(param, meta["signature"])
                        self.assertNotIn(param, meta["code"])
                    self.assertTrue(gallery.selectItem(item_id))
                    self._flush()
                    btn = self._find_button(gallery.currentPreview(), btn_text)
                    self.assertIsNotNone(btn)
                    w = self._launch_one(btn, cls)
                    self.assertFalse(hasattr(getattr(w, "navigationInterface", None), "isAutoExpandWidthEnabled"))
                    self.assertTrue(gallery.selectItem("number-box"))
                    self._flush()
        finally:
            gallery.cleanup()
            gallery.close()
            gallery.deleteLater()
            self._flush()

        # Aggregate official_windows preview factory (extra_previews.py)
        agg = create_preview_widget("official_windows")
        try:
            for cls, btn_text in ((FluentWindow, "启动 FluentWindow"), (SplitFluentWindow, "启动 SplitFluentWindow")):
                btn = self._find_button(agg, btn_text)
                self.assertIsNotNone(btn)
                w = self._launch_one(btn, cls)
                self.assertTrue(w.testAttribute(Qt.WA_DeleteOnClose))
                self.assertTrue(w.navigationInterface.isAutoExpandWidthEnabled())
                self.assertTrue(w.navigationInterface.isAutoResizeEnabled())
                self.assertTrue(w.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
                w.close()
                self.assertTrue(self._wait_until(lambda: not isValid(w)))
            ms_btn = self._find_button(agg, "启动 MSFluentWindow")
            self.assertIsNotNone(ms_btn)
            ms_w = self._launch_one(ms_btn, MSFluentWindow)
            self.assertFalse(hasattr(ms_w.navigationInterface, "isAutoExpandWidthEnabled"))
        finally:
            agg.cleanup()
            agg.close()
            agg.deleteLater()
            self._flush()

    def test_metadata_signatures_and_snippets_match_real_api(self):
        import inspect
        from shiboken6 import isValid

        for item_id, cls, _btn_text, expected_var in self.adaptive_entries:
            with self.subTest(metadata=item_id):
                item = nav.BY_ID[item_id]
                sig = inspect.signature(cls.__init__)
                for param in self.adaptive_params:
                    self.assertIs(sig.parameters[param].default, False)
                    self.assertIn(f"{param}=False", item["signature"])
                    self.assertIn(f"{param}=True", item["code"])
                self.assertIn("setMinimumWidth(560)", item["code"])
                env = {}
                exec(compile(item["code"], item_id, "exec"), env)
                self.assertIn(expected_var, env)
                win = env[expected_var]
                try:
                    self.assertIsInstance(win, cls)
                    self.assertTrue(win.navigationInterface.isAutoExpandWidthEnabled())
                    self.assertTrue(win.navigationInterface.isAutoResizeEnabled())
                    self.assertTrue(win.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
                    self.assertGreaterEqual(win.stackedWidget.count(), 2)
                finally:
                    if isValid(win):
                        win.close()
                        win.deleteLater()
                self._flush()

        # Catalog family entry official-windows keeps original id/factory & synced signature/code
        cat_entry = next(e for e in OFFICIAL_DEMOS if e["id"] == "official-windows")
        self.assertEqual(cat_entry["previewFactory"], "official_windows")
        for param in self.adaptive_params:
            self.assertIn(f"{param}=False", str(cat_entry["signature"]))
            self.assertIn(f"{param}=True", str(cat_entry["code"]))
        self.assertIn("setMinimumWidth(560)", str(cat_entry["code"]))


if __name__ == "__main__":
    unittest.main()
