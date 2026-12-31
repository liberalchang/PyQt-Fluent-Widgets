# coding:utf-8
"""Offline delivery acceptance tests for Liber Gallery G5 (docs, site, packaging, entrypoints)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtWidgets import QApplication, QLabel, QWidget

from examples.gallery import demo as legacy_demo
from examples.liber_gallery.catalog import ALL_ENTRIES, CATALOG, CATEGORIES, OFFICIAL_DEMOS
from examples.liber_gallery.official_loader import OFFICIAL_INTERFACE_SPECS
from scripts import sync_liber_docs


def _load_gallery_entry():
    path = REPO_ROOT / "packaging" / "gallery_entry.py"
    spec = importlib.util.spec_from_file_location("liber_packaging_gallery_entry", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gallery_entry = _load_gallery_entry()


DOCS_SITE_DIR = REPO_ROOT / "docs" / "site"
GALLERY_GUIDE = REPO_ROOT / "docs" / "设计文档" / "Liber Gallery 使用指南.md"
M9_GUIDE = REPO_ROOT / "docs" / "设计文档" / "M9文档补齐使用指南.md"


def _png_size(path: Path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Not PNG: {path}"
    return struct.unpack(">II", data[16:24])


def _sha256_map(root: Path, rel_paths):
    out = {}
    for rp in sorted(rel_paths, key=lambda p: p.as_posix()):
        full = root / rp
        if full.is_file():
            out[rp.as_posix()] = hashlib.sha256(full.read_bytes()).hexdigest()
    return out


class TestGalleryDeliveryDocsAndSite(unittest.TestCase):
    def test_sync_script_pure_python_without_qt_or_heavy_deps(self):
        code = (
            "import sys\n"
            "for blocked in ('PySide6', 'numpy', 'vispy', 'scipy', 'PySide6.QtWebEngineWidgets'):\n"
            "    sys.modules[blocked] = None\n"
            "from scripts import sync_liber_docs\n"
            "summary = sync_liber_docs.collect_gallery_summary()\n"
            "assert summary['docsGroupCount'] == 11\n"
            "assert summary['liberEntryCount'] == 36\n"
            "assert summary['officialEntryCount'] == 17\n"
            "assert summary['totalEntryCount'] == 53\n"
            "pages = sync_liber_docs.build_docs_liber_pages()\n"
            "assert len(pages) == 11\n"
            "print('PURE_SYNC_OK')\n"
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT)
        res = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("PURE_SYNC_OK", res.stdout)

    def test_docs_two_pass_idempotency_and_committed_consistency(self):
        node_exe = shutil.which("node")
        with tempfile.TemporaryDirectory(prefix="gallery_g5_docs_") as tmp:
            tmp_site = Path(tmp) / "site"
            shutil.copytree(DOCS_SITE_DIR, tmp_site)

            def _run_once():
                sync_liber_docs.write_data_liber_js(tmp_site / "data-liber.js")
                sync_liber_docs.sync_asset_dims(tmp_site / "asset-dims.js", tmp_site / "assets" / "liber")
                if node_exe:
                    res = subprocess.run(
                        [node_exe, str(tmp_site / "scripts" / "generate_seo.mjs")],
                        cwd=str(tmp_site),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
                rels = [
                    Path("data-liber.js"),
                    Path("asset-dims.js"),
                    Path("sitemap.xml"),
                    Path("robots.txt"),
                    Path("index.html"),
                    Path("llms.txt"),
                    Path("en/index.html"),
                    Path("feed.xml"),
                ]
                rels.extend(p.relative_to(tmp_site) for p in sorted((tmp_site / "pages").glob("*.html")))
                rels.extend(p.relative_to(tmp_site) for p in sorted((tmp_site / "en" / "pages").glob("*.html")))
                rels.extend(
                    p.relative_to(tmp_site)
                    for p in sorted(tmp_site.glob("*.txt"))
                    if re.fullmatch(r"[0-9a-f]{32}", p.stem)
                )
                return _sha256_map(tmp_site, rels)

            pass1 = _run_once()
            pass2 = _run_once()
            self.assertEqual(pass1, pass2, "Docs generation is not idempotent across two passes")

            # Committed data-liber.js must match generator output
            self.assertEqual(
                (DOCS_SITE_DIR / "data-liber.js").read_text(encoding="utf-8"),
                (tmp_site / "data-liber.js").read_text(encoding="utf-8"),
            )

            # Committed generated static pages & sitemap must match when node is available
            if node_exe:
                live_hashes = _sha256_map(
                    DOCS_SITE_DIR,
                    [Path(k) for k in pass1.keys()],
                )
                # Normalize CRLF vs LF for cross-platform git checkout stability
                for rel in sorted(pass1.keys()):
                    live_txt = (DOCS_SITE_DIR / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
                    gen_txt = (tmp_site / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
                    self.assertEqual(live_txt, gen_txt, f"Committed {rel} differs from generated output")
                self.assertEqual(len(live_hashes), len(pass1))

    def test_no_broken_relative_or_hash_links(self):
        pages_dir = DOCS_SITE_DIR / "pages"
        self.assertTrue(pages_dir.is_dir())
        attr_re = re.compile(r"""(?:href|src)="([^"#?:]+)(?:#[^"]*)?\"""" )
        broken = []
        for html_file in sorted(pages_dir.glob("*.html")):
            content = html_file.read_text(encoding="utf-8")
            for target in attr_re.findall(content):
                if target.startswith(("http://", "https://", "mailto:", "data:")):
                    continue
                resolved = (html_file.parent / target).resolve()
                try:
                    resolved.relative_to(DOCS_SITE_DIR.resolve())
                except ValueError:
                    broken.append(f"{html_file.name}: escapes site root -> {target}")
                    continue
                if not resolved.exists():
                    broken.append(f"{html_file.name}: missing target -> {target}")
        self.assertEqual(broken, [], f"Broken static links: {broken}")

        for js_name in ("data-guides.js", "data-liber.js"):
            txt = (DOCS_SITE_DIR / js_name).read_text(encoding="utf-8")
            for page_id in set(re.findall(r"#/([a-z0-9-]+)", txt)):
                self.assertTrue(
                    (pages_dir / f"{page_id}.html").exists(),
                    f"Broken hash route #/{page_id} in {js_name}",
                )

    def test_seo_discovery_artifacts(self):
        site = DOCS_SITE_DIR
        index_html = (site / "index.html").read_text(encoding="utf-8")
        en_html = (site / "en" / "index.html").read_text(encoding="utf-8")
        sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
        about_html = (site / "pages" / "about.html").read_text(encoding="utf-8")
        faq_html = (site / "pages" / "faq.html").read_text(encoding="utf-8")
        llms = (site / "llms.txt").read_text(encoding="utf-8")

        for token in ('hreflang="en"', '"SoftwareApplication"', 'href="en/"', 'property="og:image"'):
            self.assertIn(token, index_html)
        self.assertIn("https://liberalchang.github.io/PySide6-Fluent-Kit/en/", sitemap)
        self.assertIn("xhtml:link", sitemap)
        self.assertIn('hreflang="x-default"', sitemap)
        self.assertIn("BreadcrumbList", about_html)
        self.assertIn('property="og:image"', about_html)
        self.assertIn('"FAQPage"', faq_html)
        self.assertIn('<html lang="en">', en_html)
        self.assertIn('rel="canonical" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/"', en_html)
        self.assertIn('hreflang="zh-CN"', en_html)
        self.assertIn('"FAQPage"', en_html)

        for rel in ("index.html", "en/index.html", "pages/about.html", "pages/faq.html", "pages/windows.html"):
            text = (site / rel).read_text(encoding="utf-8")
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
            self.assertTrue(blocks, f"missing JSON-LD in {rel}")
            for block in blocks:
                json.loads(block)

        attr_re = re.compile(r'(?:href|src)="([^"#?:]+)(?:#[^"]*)?"')
        broken = []
        for target in attr_re.findall(en_html):
            if target.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            resolved = (site / "en" / target).resolve()
            if resolved == site.resolve():
                continue
            if not resolved.exists() or site.resolve() not in resolved.parents:
                broken.append(target)
        self.assertEqual(broken, [], f"Broken English landing links: {broken}")

        key_files = sorted(p for p in site.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem))
        self.assertEqual(len(key_files), 1)
        key = key_files[0].stem
        self.assertEqual(key_files[0].read_text(encoding="utf-8").strip(), key)
        generator = (site / "scripts" / "generate_seo.mjs").read_text(encoding="utf-8")
        self.assertIn(f"const INDEXNOW_KEY = '{key}';", generator)

        self.assertTrue(llms.startswith("# PySide6-Fluent-Kit\n"))
        self.assertIn("https://liberalchang.github.io/PySide6-Fluent-Kit/en/", llms)
        self.assertIn("https://liberalchang.github.io/PySide6-Fluent-Kit/sitemap.xml", llms)
        self.assertGreaterEqual(llms.count("/pages/"), 57)

        ia_zh_src = (site / "data-ia.js").read_text(encoding="utf-8")
        ia_en_src = (site / "data-ia.en.js").read_text(encoding="utf-8")
        for pid in ("basic-charts", "basic-drawing", "basic-ai"):
            self.assertIn(f'"pageId": "{pid}"', ia_zh_src)
            self.assertIn(f'"pageId": "{pid}"', ia_en_src)
            self.assertIn(f"pages/{pid}.html", sitemap)
            self.assertIn(f"en/pages/{pid}.html", sitemap)
            self.assertIn(f"/pages/{pid}.html", llms)
            self.assertIn(f"/en/pages/{pid}.html", llms)
            for rel, asset_prefix in ((f"pages/{pid}.html", "assets/widgets/"), (f"en/pages/{pid}.html", "assets/en/widgets/")):
                html = (site / rel).read_text(encoding="utf-8")
                self.assertIn(asset_prefix, html)
                self.assertIn('<section class="seo-subcategory"', html)
        charts_html = (site / "pages" / "basic-charts.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/charts/LineChart.png", charts_html)
        self.assertIn("../assets/widgets/charts/EChartsWidget.png", charts_html)
        drawing_html = (site / "pages" / "basic-drawing.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/drawing/ImageAsset.png", drawing_html)
        self.assertIn("../assets/widgets/drawing/ColorBar.png", drawing_html)
        ai_html = (site / "pages" / "basic-ai.html").read_text(encoding="utf-8")
        self.assertIn("../assets/widgets/ai/StreamingChatView.png", ai_html)
        self.assertIn("../assets/widgets/ai/ToolCallCard.png", ai_html)

        spec = importlib.util.spec_from_file_location(
            "submit_indexnow_tool", REPO_ROOT / "scripts" / "submit_indexnow.py"
        )
        assert spec is not None and spec.loader is not None
        submit_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(submit_mod)
        payload, key_file = submit_mod.build_payload(site)
        self.assertEqual(payload["key"], key)
        self.assertTrue(payload["keyLocation"].endswith(f"/{key_file.name}"))
        self.assertGreaterEqual(len(payload["urlList"]), 59)

    @staticmethod
    def _load_js_window_array(js_path: Path, var_name: str):
        node = shutil.which("node")
        if not node:
            return None
        code = (
            "const fs=require('fs'),vm=require('vm');"
            "const s={window:{}};vm.createContext(s);"
            "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),s,{filename:process.argv[1]});"
            "process.stdout.write(JSON.stringify(s.window[process.argv[2]]||[]));"
        )
        res = subprocess.run(
            [node, "-e", code, str(js_path), var_name],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
        assert res.returncode == 0, res.stderr + res.stdout
        return json.loads(res.stdout)

    @staticmethod
    def _load_js_window_object(js_path: Path, var_name: str):
        node = shutil.which("node")
        if not node:
            return {}
        code = (
            "const fs=require('fs'),vm=require('vm');"
            "const s={window:{}};vm.createContext(s);"
            "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),s,{filename:process.argv[1]});"
            "process.stdout.write(JSON.stringify(s.window[process.argv[2]]||{}));"
        )
        res = subprocess.run(
            [node, "-e", code, str(js_path), var_name],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
        assert res.returncode == 0, res.stderr + res.stdout
        return json.loads(res.stdout)

    @staticmethod
    def _normalize_widget_shape(w):
        api = w.get("api") or {}
        return {
            "id": w.get("id"),
            "aliases": sorted(w.get("aliases") or []),
            "origin": w.get("origin") or "",
            "extraDep": bool(w.get("extraDep")),
            "images": len(w.get("images") or []),
            "hasSummary": bool(w.get("summary")),
            "hasDifference": bool(w.get("difference")),
            "apiKeys": sorted(k for k in ("importPath", "signature", "methods", "signals", "scenes") if api.get(k)),
            "notes": len(w.get("notes") or []),
            "examples": [(e.get("lang") or "python", e.get("kind") or "") for e in (w.get("examples") or [])],
            "hasCode": bool(w.get("code")),
            "codeKind": w.get("codeKind") or "",
        }

    @classmethod
    def _normalize_page_shape(cls, p):
        def section_shape(s):
            t = s.get("table")
            sw = s.get("switcher")
            return {
                "id": s.get("id"),
                "aliases": sorted(s.get("aliases") or []),
                "keys": sorted(s.keys()),
                "hasHeading": bool(s.get("heading")),
                "paragraphs": len(s.get("paragraphs") or []),
                "paragraphsAfter": len(s.get("paragraphsAfter") or []),
                "bullets": len(s.get("bullets") or []),
                "codeBlocks": [(c.get("lang") or "", c.get("kind") or "", bool(c.get("title"))) for c in (s.get("codeBlocks") or [])],
                "images": len(s.get("images") or []),
                "table": ([len(t.get("headers") or []), len(t.get("rows") or []), [len(r) for r in (t.get("rows") or [])]] if t else None),
                "switcher": ({"id": sw.get("id"), "options": [(o.get("key"), o.get("lang") or "") for o in (sw.get("options") or [])]} if sw else None),
                "callout": bool(s.get("callout")),
            }
        return {
            "id": p.get("id"),
            "topGroup": p.get("topGroup") or "",
            "origin": p.get("origin") or "",
            "isHome": bool(p.get("isHome")),
            "hasModule": bool(p.get("module")),
            "hasImportHint": bool(p.get("importHint")),
            "hasLead": bool(p.get("lead")),
            "stats": len(p.get("stats") or []),
            "overviewItems": len(p.get("overviewItems") or []),
            "callout": bool(p.get("callout")),
            "sections": [section_shape(s) for s in (p.get("sections") or [])],
            "widgetGroups": [
                {"hasTitle": bool(g.get("title")), "widgets": [cls._normalize_widget_shape(w) for w in (g.get("widgets") or [])]}
                for g in (p.get("widgetGroups") or [])
            ],
            "widgets": [cls._normalize_widget_shape(w) for w in (p.get("widgets") or [])],
        }

    def test_english_docs_structure_and_static_site(self):
        site = DOCS_SITE_DIR
        node = shutil.which("node")
        cjk_re = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]")

        en_guides_path = site / "data-guides.en.js"
        app_en_path = site / "app.en.js"
        en_index_path = site / "en" / "index.html"
        self.assertTrue(en_guides_path.is_file(), "Missing docs/site/data-guides.en.js")
        self.assertTrue(app_en_path.is_file(), "Missing docs/site/app.en.js")
        self.assertTrue(en_index_path.is_file(), "Missing docs/site/en/index.html")

        # English SPA shell mirrors Chinese site structure and English-only UI copy
        en_index = en_index_path.read_text(encoding="utf-8")
        zh_index = (site / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', en_index)
        self.assertIn('href="../styles.css"', en_index)
        self.assertIn('src="../data-guides.en.js"', en_index)
        self.assertIn('src="../app.en.js"', en_index)
        self.assertIn('data-lang-switch="zh"', en_index)
        self.assertIn('data-lang-switch="en"', zh_index)
        for dom_id in (
            "site-header", "mobile-menu-btn", "search-trigger", "theme-toggle",
            "sidebar", "sidebar-content", "doc-main", "doc-article", "doc-footer",
            "outline-nav", "search-modal", "search-input", "search-results",
            "mobile-outline-toggle", "lightbox", "toast",
        ):
            self.assertIn(f'id="{dom_id}"', en_index, f"English SPA missing #{dom_id}")
            self.assertIn(f'id="{dom_id}"', zh_index, f"Chinese SPA missing #{dom_id}")
        self.assertIsNone(cjk_re.search(en_index), "English SPA shell contains CJK text")
        app_en = app_en_path.read_text(encoding="utf-8")
        self.assertIsNone(cjk_re.search(app_en), "app.en.js contains CJK UI text")
        for token in (
            "DOCS_GUIDES_EN", "DOCS_IA_EN",
            "updateLangSwitch", "data-lang-switch", "resolveAssetSrc",
            "LEGACY_ROUTES", "data-origin-filter",
        ):
            self.assertIn(token, app_en)
        en_ia_src = (site / "data-ia.en.js").read_text(encoding="utf-8")
        for token in (
            "Getting Started", "Basic Controls", "Materials & Theme",
            "Engineering Components", "Menus & Commands", "Feedback & Dialogs",
            "Data & Forms", "Navigation", "Appearance & Labels", "Multimedia",
        ):
            self.assertIn(token, en_ia_src)

        en_guides_src = en_guides_path.read_text(encoding="utf-8")
        self.assertIsNone(cjk_re.search(en_guides_src), "data-guides.en.js contains CJK text")
        if node:
            zh_guides = self._load_js_window_array(site / "data-guides.js", "DOCS_GUIDES")
            en_guides = self._load_js_window_array(en_guides_path, "DOCS_GUIDES_EN")
            self.assertEqual(len(zh_guides), 11)
            self.assertEqual(len(en_guides), len(zh_guides))
            self.assertEqual([p["id"] for p in en_guides], [p["id"] for p in zh_guides])
            for zh_p, en_p in zip(zh_guides, en_guides):
                self.assertEqual(
                    self._normalize_page_shape(en_p),
                    self._normalize_page_shape(zh_p),
                    f"English guide structure differs for {zh_p['id']}",
                )
                self.assertEqual(sorted(en_p.keys()), sorted(zh_p.keys()), f"Top-level keys differ for {zh_p['id']}")

            # Optional EN data files from parallel workers: verify full parity when present in this branch.
            en_data_pairs = [
                ("data-official.js", "data-official.en.js", "DOCS_OFFICIAL", "DOCS_OFFICIAL_EN", 19),
                ("data-custom.js", "data-custom.en.js", "DOCS_CUSTOM", "DOCS_CUSTOM_EN", 16),
                ("data-liber.js", "data-liber.en.js", "DOCS_LIBER", "DOCS_LIBER_EN", 11),
            ]
            en_all_pages = list(en_guides)
            for zh_file, en_file, zh_var, en_var, expected_count in en_data_pairs:
                en_path = site / en_file
                if not en_path.is_file():
                    continue
                zh_pages = self._load_js_window_array(site / zh_file, zh_var)
                en_pages = self._load_js_window_array(en_path, en_var)
                self.assertEqual(len(zh_pages), expected_count)
                self.assertEqual(len(en_pages), len(zh_pages), f"Page count differs in {en_file}")
                self.assertEqual([p["id"] for p in en_pages], [p["id"] for p in zh_pages])
                for zh_p, en_p in zip(zh_pages, en_pages):
                    self.assertEqual(
                        self._normalize_page_shape(en_p),
                        self._normalize_page_shape(zh_p),
                        f"English structure differs for {zh_p['id']} in {en_file}",
                    )
                en_all_pages.extend(en_pages)

            # Generated EN static pages: canonical IA pages plus legacy redirect pages
            en_pages_dir = site / "en" / "pages"
            self.assertTrue(en_pages_dir.is_dir(), "Missing docs/site/en/pages")
            en_ia = self._load_js_window_object(site / "data-ia.en.js", "DOCS_IA_EN")
            en_page_ids = [p["id"] for p in en_guides] + [p["id"] for p in en_ia["pages"]]
            canonical_en_ids = set(en_page_ids)
            legacy_en_ids = [p["id"] for p in en_all_pages if p["id"] not in canonical_en_ids]
            self.assertGreaterEqual(len(en_page_ids), 28)
            all_en_data = all((site / f).is_file() for f in ("data-official.en.js", "data-custom.en.js", "data-liber.en.js"))
            assets_en_present = (site / "assets" / "en").is_dir()
            ui_forbidden = ("上一页", "下一页", "交互式文档", "全部文档页面", "快捷导航", "文档静态页面目录")
            link_re = re.compile(r'(?:href|src)="([^"#?:]+)(?:#[^"]*)?"')
            for page_id in en_page_ids:
                en_page = en_pages_dir / f"{page_id}.html"
                self.assertTrue(en_page.is_file(), f"Missing English static page {en_page.name}")
                html = en_page.read_text(encoding="utf-8")
                self.assertIn('<html lang="en"', html)
                self.assertIn(f'rel="canonical" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/{page_id}.html"', html)
                self.assertIn(f'hreflang="zh-CN" href="https://liberalchang.github.io/PySide6-Fluent-Kit/pages/{page_id}.html"', html)
                for bad in ui_forbidden:
                    self.assertNotIn(bad, html, f"Chinese UI copy '{bad}' in {en_page.name}")
                blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
                self.assertTrue(blocks, f"missing JSON-LD in {en_page.name}")
                for block in blocks:
                    json.loads(block)
                for target in link_re.findall(html):
                    if target.startswith(("http://", "https://", "mailto:", "data:")):
                        continue
                    resolved = (en_page.parent / target).resolve()
                    if site.resolve() not in resolved.parents and resolved != site.resolve():
                        self.fail(f"{en_page.name}: link escapes site root -> {target}")
                    if target.startswith("../../assets/en/"):
                        if not assets_en_present and all_en_data:
                            # Assets are delivered by the parallel screenshot worker.
                            continue
                    if target.endswith(".html") and not all_en_data:
                        # Cross-page links resolve once the parallel EN widget data lands; only guide targets exist now.
                        if resolved.name.replace(".html", "") not in en_page_ids:
                            continue
                    self.assertTrue(resolved.exists(), f"{en_page.name}: missing link target -> {target}")

            # Legacy pages are retained as static redirect stubs to the new IA pages
            for page_id in legacy_en_ids:
                en_page = en_pages_dir / f"{page_id}.html"
                self.assertTrue(en_page.is_file(), f"Missing English legacy redirect page {en_page.name}")
                html = en_page.read_text(encoding="utf-8")
                self.assertIn('<html lang="en"', html)
                self.assertIn('http-equiv="refresh"', html)
                self.assertIn('rel="canonical" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/', html)
                blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
                self.assertTrue(blocks, f"missing JSON-LD in legacy {en_page.name}")
                for block in blocks:
                    json.loads(block)

            # Chinese static pages point to the English counterpart when it exists
            zh_about = (site / "pages" / "about.html").read_text(encoding="utf-8")
            self.assertIn(
                'hreflang="en" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/about.html"',
                zh_about,
            )

        # EN index injects crawlable directory and valid JSON-LD / hreflang
        self.assertIn("<!-- EN-SEO-FOOTER-START -->", en_index)
        self.assertIn("EN-SEO-NOSCRIPT-END", en_index)
        self.assertIn("pages/about.html", en_index)
        en_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', en_index, re.S)
        self.assertTrue(en_blocks)
        for block in en_blocks:
            json.loads(block)
        self.assertIn('rel="canonical" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/"', en_index)
        self.assertIn('hreflang="zh-CN"', en_index)

        # Sitemap carries hreflang alternates and English static URLs; llms.txt links English entry
        sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
        llms = (site / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/about.html", sitemap)
        self.assertIn('hreflang="en" href="https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/about.html"', sitemap)
        self.assertIn('hreflang="zh-CN" href="https://liberalchang.github.io/PySide6-Fluent-Kit/pages/about.html"', sitemap)
        self.assertIn("## English documentation pages", llms)
        self.assertIn("https://liberalchang.github.io/PySide6-Fluent-Kit/en/pages/about.html", llms)

    def test_legacy_routes_groups_and_screenshots_preserved(self):
        index_html = (DOCS_SITE_DIR / "index.html").read_text(encoding="utf-8")
        app_js = (DOCS_SITE_DIR / "app.js").read_text(encoding="utf-8")
        data_liber_txt = (DOCS_SITE_DIR / "data-liber.js").read_text(encoding="utf-8")
        dims_txt = (DOCS_SITE_DIR / "asset-dims.js").read_text(encoding="utf-8")

        self.assertNotIn('data-top-group="liber"', index_html)
        self.assertNotIn("grp-liber", app_js)
        self.assertFalse((DOCS_SITE_DIR / "pages" / "liber-gallery.html").exists())

        m = re.search(r"window\.DOCS_LIBER\s*=\s*(\[[\s\S]*\]);\s*$", data_liber_txt)
        self.assertIsNotNone(m)
        pages = json.loads(m.group(1))
        self.assertEqual(len(pages), len(CATEGORIES))
        self.assertEqual({p["id"] for p in pages}, {c["pageId"] for c in CATEGORIES})
        ia_zh = self._load_js_window_object(DOCS_SITE_DIR / "data-ia.js", "DOCS_IA")
        self.assertIn("legacyRoutes", ia_zh)
        nav_page_ids = {
            cat["pageId"]
            for grp in ia_zh["nav"]["groups"]
            for cat in grp.get("categories", [])
        }
        for p in pages:
            self.assertIn(p["topGroup"], ("official", "custom"))
            self.assertIn(p["id"], ia_zh["legacyRoutes"])
            self.assertNotIn(p["id"], nav_page_ids, f"{p['id']} must not appear in the new navigation")
            legacy_html = (DOCS_SITE_DIR / "pages" / f"{p['id']}.html").read_text(encoding="utf-8")
            self.assertIn('http-equiv="refresh"', legacy_html)

        dm = re.search(r"window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\});\s*$", dims_txt)
        self.assertIsNotNone(dm)
        dims = json.loads(dm.group(1))
        for entry in CATALOG:
            rel = str(entry.get("screenshot", "")).strip()
            if not rel:
                continue
            shot = DOCS_SITE_DIR / rel
            self.assertTrue(shot.exists(), f"Missing screenshot {rel}")
            self.assertEqual(dims[rel], list(_png_size(shot)), f"Dim mismatch for {rel}")

    def test_guides_readme_and_hygiene_checks(self):
        self.assertTrue(GALLERY_GUIDE.exists())
        guide_txt = GALLERY_GUIDE.read_text(encoding="utf-8")
        for token in (
            "13 个功能类别",
            "全部类别",
            "全部来源",
            "同类控件",
            "Ctrl+K",
            "Esc",
            "Tab",
            "selectItem",
            "itemSelected",
            "selectEntry",
            "entrySelected",
            "currentPreview()",
            "M14",
            "M15",
            "M16",
            "targetKey",
            "--legacy",
            "--smoke-report",
            "--smoke-items",
            "--smoke-items-only",
            "docs/site/assets/liber/scene-viewer-page.png",
        ):
            self.assertIn(token, guide_txt, f"Missing '{token}' in Gallery guide")

        self.assertIn("Liber%20Gallery%20使用指南.md", M9_GUIDE.read_text(encoding="utf-8"))

        readme_zh = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (REPO_ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn("13 个功能类别", readme_zh)
        self.assertIn("Liber Gallery", readme_zh)
        self.assertIn("13 functional categories", readme_en)
        self.assertIn("Liber Gallery", readme_en)

        demo_txt = (REPO_ROOT / "examples" / "gallery" / "demo.py").read_text(encoding="utf-8")
        self.assertNotIn("9 大分类", demo_txt)
        self.assertIn("13 个功能类别", demo_txt)

        # No local machine absolute paths or unpublished wording in changed delivery files
        forbidden_paths = re.compile(r"D:/libercode|D:\\libercode|C:/Users/|C:\\Users\\", re.IGNORECASE)
        unpublished = re.compile(
            r"尚未发布|未发布|尚未发包|未发包|尚未发版|未发版|仅位于[^。；\n]*源码|not yet released|not yet published|源码分支专属",
            re.IGNORECASE,
        )
        checked = [
            GALLERY_GUIDE,
            REPO_ROOT / "README.md",
            REPO_ROOT / "README.en.md",
            REPO_ROOT / "scripts" / "sync_liber_docs.py",
            REPO_ROOT / "packaging" / "gallery_entry.py",
            DOCS_SITE_DIR / "data-guides.js",
            DOCS_SITE_DIR / "data-liber.js",
            DOCS_SITE_DIR / "index.html",
            DOCS_SITE_DIR / "scripts" / "generate_seo.mjs",
        ]
        for path in checked:
            txt = path.read_text(encoding="utf-8")
            self.assertIsNone(forbidden_paths.search(txt), f"Local machine path leaked in {path}")
            self.assertIsNone(unpublished.search(txt), f"Unpublished wording found in {path}")
        self.assertIsNone(unpublished.search(M9_GUIDE.read_text(encoding="utf-8")))


class _MockPreview(QWidget):
    def __init__(self, text: str = "OK", parent=None):
        super().__init__(parent)
        self._label = QLabel(text, self)


class _MockEChartsPreview(_MockPreview):
    def __init__(self, parent=None):
        super().__init__("ECharts mounted", parent)
        self._info_label = QLabel("已挂载", self)
        self._mounted_state = {"chart": object()}

    def _mount_real(self):
        self._mounted_state["chart"] = object()


class _MockScenePreview(_MockPreview):
    def __init__(self, parent=None):
        super().__init__("Scene ready", parent)

        class _SV(QWidget):
            backend_name = "mock"

            def layers(self):
                return ["l1"]

            def is_degraded(self):
                return False

        self.sceneView = _SV(self)


class _MockGalleryWindow:
    def __init__(self, *, embedded_cls, wrong_official_id: str = "", item_map=None, broken_item_id: str = ""):
        self._embedded_cls = embedded_cls
        self._wrong_official_id = wrong_official_id
        self._item_map = dict(item_map or {})
        self._broken_item_id = broken_item_id
        self._preview = None
        self._active_entry = ""
        self._active_item = ""
        self._embedded_ids = {
            str(e["id"])
            for e in ALL_ENTRIES
            if str(e.get("previewFactory", "")) in OFFICIAL_INTERFACE_SPECS
        }
        self._created = []

    def _set_preview(self, widget):
        self._created.append(widget)
        self._preview = widget

    def selectEntry(self, eid: str) -> bool:
        self._active_entry = eid
        self._active_item = eid
        if eid in self._embedded_ids:
            if eid == self._wrong_official_id:
                self._set_preview(_MockPreview(f"wrong:{eid}"))
            else:
                self._set_preview(self._embedded_cls())
        elif eid == "echarts-chart":
            self._set_preview(_MockEChartsPreview())
        elif eid == "scene-viewer-page":
            self._set_preview(_MockScenePreview())
        else:
            self._set_preview(_MockPreview(eid))
        return True

    def selectItem(self, item_id: str) -> bool:
        if item_id not in self._item_map:
            return False
        item = self._item_map[item_id]
        self._active_item = item_id
        self._active_entry = str(item["entryId"])
        if item_id == self._broken_item_id:
            self._set_preview(_MockPreview("预览加载失败"))
        else:
            self._set_preview(_MockPreview(item_id))
        return True

    def activeEntryId(self) -> str:
        return self._active_entry

    def activeItemId(self) -> str:
        return self._active_item

    def currentPreview(self):
        return self._preview

    def showMaximized(self):
        return None

    def showNormal(self):
        return None

    def resize(self, _w, _h):
        return None

    def cleanup(self):
        for w in self._created:
            w.deleteLater()
        self._created.clear()

    def close(self):
        return True


class TestGalleryDeliveryPackagingAndEntrypoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _fake_gnav_module(self, items):
        mod = types.ModuleType("examples.liber_gallery.gallery_navigation")
        mod.ITEMS = items
        return mod

    def _sample_items(self):
        return [
            {
                "itemId": "official-text/line-edit",
                "entryId": "official-text",
                "typeId": "input",
                "displayName": "LineEdit",
                "targetKey": "line-edit",
                "code": "from fluentkit import LineEdit\n",
            },
            {
                "itemId": "official-supplement/header-card-widget",
                "entryId": "official-supplement",
                "typeId": "cards",
                "displayName": "HeaderCardWidget",
                "targetKey": "header-card-widget",
                "code": "from fluentkit import HeaderCardWidget\n",
            },
            {
                "itemId": "number-box",
                "entryId": "number-box",
                "typeId": "input",
                "displayName": "NumberBox",
                "targetKey": "",
                "code": "from fluentkit import NumberBox\n",
            },
        ]

    def test_smoke_report_full_checks_53_entries_12_official_and_items(self):
        from examples.gallery.app.view.gallery_interface import GalleryInterface

        class _FakeOfficial(GalleryInterface):
            def __init__(self):
                super().__init__("Mock Official", "Sub")

        items = self._sample_items()
        item_map = {it["itemId"]: it for it in items}
        win = _MockGalleryWindow(embedded_cls=_FakeOfficial, item_map=item_map)
        fake_gnav = self._fake_gnav_module(items)

        with tempfile.TemporaryDirectory(prefix="g5_smoke_") as tmp:
            report_path = Path(tmp) / "smoke.json"
            with mock.patch.dict(sys.modules, {"examples.liber_gallery.gallery_navigation": fake_gnav}):
                rc = gallery_entry._run_smoke_report(self.app, win, report_path, require_items=True)
            self.assertEqual(rc, 0)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["total_entries"], 53)
            self.assertEqual(report["switched_ok"], 53)
            self.assertEqual(report["official_embedded_total"], 12)
            self.assertEqual(report["official_embedded_ok"], 12)
            self.assertEqual(report["official_embedded_errors"], [])
            self.assertTrue(report["items_check"]["available"])
            self.assertEqual(report["items_check"]["total_items"], 3)
            self.assertEqual(report["items_check"]["checked_ok"], 3)
            self.assertEqual(report["errors"], [])

    def test_smoke_report_catches_non_gallery_interface_official_page(self):
        from examples.gallery.app.view.gallery_interface import GalleryInterface

        class _FakeOfficial(GalleryInterface):
            def __init__(self):
                super().__init__("Mock Official", "Sub")

        win = _MockGalleryWindow(embedded_cls=_FakeOfficial, wrong_official_id="official-text")
        fake_gnav = self._fake_gnav_module(self._sample_items())

        with tempfile.TemporaryDirectory(prefix="g5_smoke_bad_") as tmp:
            report_path = Path(tmp) / "smoke.json"
            with mock.patch.dict(sys.modules, {"examples.liber_gallery.gallery_navigation": fake_gnav}):
                rc = gallery_entry._run_smoke_report(self.app, win, report_path)
            self.assertNotEqual(rc, 0)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["official_embedded_ok"], 11)
            self.assertTrue(
                any("official_type_mismatch:official-text" in e for e in report["official_embedded_errors"])
            )

    def test_smoke_items_missing_module_and_items_only_mode(self):
        from examples.gallery.app.view.gallery_interface import GalleryInterface

        class _FakeOfficial(GalleryInterface):
            def __init__(self):
                super().__init__("Mock Official", "Sub")

        with tempfile.TemporaryDirectory(prefix="g5_smoke_items_") as tmp:
            # Missing gallery_navigation: optional in default mode, fatal with --smoke-items
            report_opt = Path(tmp) / "opt.json"
            win1 = _MockGalleryWindow(embedded_cls=_FakeOfficial)
            with mock.patch.dict(sys.modules, {"examples.liber_gallery.gallery_navigation": None}):
                rc1 = gallery_entry._run_smoke_report(self.app, win1, report_opt, require_items=False)
            self.assertEqual(rc1, 0)
            d1 = json.loads(report_opt.read_text(encoding="utf-8"))
            self.assertFalse(d1["items_check"]["available"])
            self.assertEqual(d1["items_check"]["missing_module"], "examples.liber_gallery.gallery_navigation")

            report_req = Path(tmp) / "req.json"
            win2 = _MockGalleryWindow(embedded_cls=_FakeOfficial)
            with mock.patch.dict(sys.modules, {"examples.liber_gallery.gallery_navigation": None}):
                rc2 = gallery_entry._run_smoke_report(self.app, win2, report_req, require_items=True)
            self.assertNotEqual(rc2, 0)
            d2 = json.loads(report_req.read_text(encoding="utf-8"))
            self.assertTrue(any("items_module_missing" in e for e in d2["errors"]))

            # --smoke-items-only skips old 53 entry loop and catches broken item
            items = self._sample_items()
            item_map = {it["itemId"]: it for it in items}
            fake_gnav = self._fake_gnav_module(items)
            win3 = _MockGalleryWindow(
                embedded_cls=_FakeOfficial,
                item_map=item_map,
                broken_item_id="official-supplement/header-card-widget",
            )
            report_only = Path(tmp) / "only.json"
            with mock.patch.dict(sys.modules, {"examples.liber_gallery.gallery_navigation": fake_gnav}):
                rc3 = gallery_entry._run_smoke_report(self.app, win3, report_only, items_only=True)
            self.assertNotEqual(rc3, 0)
            d3 = json.loads(report_only.read_text(encoding="utf-8"))
            self.assertEqual(d3["mode"], "items_only")
            self.assertEqual(d3["switched_ok"], 0)
            self.assertEqual(d3["items_check"]["checked_ok"], 2)
            self.assertTrue(
                any("item_fallback:official-supplement/header-card-widget" in e for e in d3["errors"])
            )

    def test_legacy_demo_forwarding_and_flag(self):
        with mock.patch("examples.liber_gallery.main.main", return_value=0) as m_unified:
            self.assertEqual(legacy_demo.main([]), 0)
            m_unified.assert_called_once()
        with mock.patch.object(legacy_demo, "_run_legacy", return_value=0) as m_legacy:
            self.assertEqual(legacy_demo.main(["--legacy"]), 0)
            m_legacy.assert_called_once_with([])


if __name__ == "__main__":
    unittest.main()
