# coding:utf-8
"""Synchronize Liber Gallery catalog metadata & screenshots to docs/site/.

Single source of truth for docs/site groups, routes, and screenshots:
    examples/liber_gallery/catalog.py (validated & enriched via dev_metadata.py)

Desktop Gallery functional navigation (13 functional types + control-level
items) lives in examples/liber_gallery/gallery_navigation.py and intentionally
does NOT alter docs/site routes, groups, or screenshot paths.

Pure Python at module import time: importing this module must never import
PySide6, NumPy, Vispy, or WebEngine.

Usage (from repo root):
    python scripts/sync_liber_docs.py                     # generate docs/site/data-liber.js & sync existing asset dims
    python scripts/sync_liber_docs.py --screenshots       # also render offscreen Gallery PNG screenshots
    python scripts/sync_liber_docs.py --metadata-report p # optionally write dev_metadata crossref JSON

Idempotent: repeated runs with the same catalog and PNGs produce byte-identical outputs.
"""

import argparse
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.liber_gallery.catalog import CATALOG, CATEGORIES
from examples.liber_gallery.dev_metadata import (
    METADATA_SCHEMA_VERSION,
    build_versioned_metadata,
    validate_metadata,
)

DOCS_SITE_DIR = REPO_ROOT / "docs" / "site"
DATA_LIBER_PATH = DOCS_SITE_DIR / "data-liber.js"
ASSET_DIMS_PATH = DOCS_SITE_DIR / "asset-dims.js"
LIBER_ASSETS_DIR = DOCS_SITE_DIR / "assets" / "liber"


_DOCS_PAGE_META: Dict[str, Tuple[str, str, str]] = {
    # category_id -> (sidebar category title, topGroup, origin)
    "input": ("基本输入", "official", "custom"),
    "data": ("数据视图、表格与表单", "official", "enhanced"),
    "navigation": ("窗口与导航", "official", "enhanced"),
    "command": ("窗口与导航", "official", "enhanced"),
    "windows": ("窗口与导航", "custom", "custom"),
    "layout": ("布局与卡片", "official", "custom"),
    "feedback": ("反馈与浮层", "official", "custom"),
    "icons": ("通用与扩展图标", "custom", "custom"),
    "drawing": ("图表与绘图", "custom", "custom"),
    "charts": ("图表与绘图", "custom", "custom"),
    "ai": ("聊天与 AI", "custom", "custom"),
}


def build_docs_liber_pages(metadata: Optional[Dict[str, Any]] = None) -> List[Dict[str, object]]:
    """Transform catalog entries (validated via dev_metadata) into docs/site page schema.

    Pages are mapped directly into the existing docs/site navigation groups
    (no standalone top-level 'liber'/'Gallery' tab). Legacy routes, categoryId,
    and pageId remain unchanged.
    """
    meta = metadata if metadata is not None else build_versioned_metadata(repo_root=REPO_ROOT)
    meta_entries: Dict[str, Dict[str, Any]] = meta.get("entries") or {}
    pages: List[Dict[str, object]] = []

    for cat in CATEGORIES:
        cid = cat["id"]
        doc_category, top_group, page_origin = _DOCS_PAGE_META.get(
            cid, (cat["label"], "custom", "custom")
        )
        items = [item for item in CATALOG if item["categoryId"] == cid]
        widgets = []
        for item in items:
            eid = str(item["id"])
            rec = meta_entries.get(eid)
            if rec is None:
                raise ValueError(f"catalog entry '{eid}' missing from dev_metadata.build_versioned_metadata()")
            if rec.get("legacyCategoryId") != cid:
                raise ValueError(
                    f"catalog entry '{eid}' categoryId mismatch: catalog='{cid}', dev_metadata='{rec.get('legacyCategoryId')}'"
                )
            if rec.get("docPageId") and rec.get("docPageId") != cat["pageId"]:
                raise ValueError(
                    f"catalog entry '{eid}' docPageId mismatch: category='{cat['pageId']}', dev_metadata='{rec.get('docPageId')}'"
                )
            api: Dict[str, str] = {
                "importPath": str(rec.get("importPath") or item["importPath"]),
                "signature": str(rec.get("signature") or item["signature"]),
                "methods": str(rec.get("methods") or item["methods"]),
                "signals": str(rec.get("signals") or item["signals"]),
            }
            entry_doc: Dict[str, object] = {
                "id": eid,
                "name": str(rec.get("title") or item["title"]),
                "origin": str(rec.get("origin") or item.get("origin", "custom")),
                "summary": str(item["summary"]),
                "api": api,
                "keywords": str(item.get("keywords", "")),
                "code": str(item["code"]).rstrip("\n"),
                "codeKind": "snippet",
                "codeTitle": f"{item['title']} 示例",
            }
            extra_dep = str(rec.get("extraDep") if rec.get("extraDep") is not None else item.get("extraDep", "")).strip()
            if extra_dep:
                entry_doc["extraDep"] = extra_dep
            shot = str(rec.get("screenshot") if rec.get("screenshot") is not None else item.get("screenshot", "")).strip()
            if shot:
                entry_doc["images"] = [
                    {
                        "src": shot,
                        "alt": f"{item['title']} 统一桌面 Gallery 预览",
                        "caption": f"{item['title']}（统一桌面 Gallery 渲染）",
                    }
                ]
            widgets.append(entry_doc)

        pages.append(
            {
                "id": cat["pageId"],
                "title": f"{cat['label']}（M3–M9 扩展）",
                "category": doc_category,
                "topGroup": top_group,
                "module": "examples.liber_gallery.catalog",
                "importHint": f"python examples/liber_gallery/main.py  # 分类：{cat['label']}",
                "origin": page_origin,
                "callout": {
                    "type": "info",
                    "text": "本页收录 Liber 新增与增强组件，均可从 `qfluentwidgets` 或对应子包导入。统一桌面 Gallery 按 13 个功能类别与控件级入口导航，兼容 53 个原始演示（17 官方 + 5 增强 + 31 二开）及 M14–M16 扩展入口。版本新增清单见 [更新说明](#/changelog)。"
                },
                "lead": cat["description"],
                "widgets": widgets,
            }
        )

    return pages


def write_data_liber_js(
    output_path: Path = DATA_LIBER_PATH,
    *,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    pages = build_docs_liber_pages(metadata=metadata)
    payload = json.dumps(pages, ensure_ascii=False, indent=2)
    content = (
        "// Auto-generated by scripts/sync_liber_docs.py from examples/liber_gallery/catalog.py\n"
        "// Do not edit manually; re-run the sync script after updating catalog.py.\n"
        f"window.DOCS_LIBER = {payload};\n"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8", newline="\n")
    return content


def build_metadata_crossref(metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build deterministic mapping table between docs/site pages and dev_metadata entries."""
    meta = metadata if metadata is not None else build_versioned_metadata(repo_root=REPO_ROOT)
    pages = build_docs_liber_pages(metadata=meta)
    page_by_id = {str(p["id"]): p for p in pages}

    rows: List[Dict[str, Any]] = []
    for eid in sorted((meta.get("entries") or {}).keys()):
        rec = meta["entries"][eid]
        doc_page_id = str(rec.get("docPageId", ""))
        rows.append(
            {
                "entryId": eid,
                "origin": rec.get("origin"),
                "legacyCategoryId": rec.get("legacyCategoryId"),
                "typeId": rec.get("typeId"),
                "docPageId": doc_page_id,
                "inDocsLiber": doc_page_id in page_by_id,
                "module": rec.get("module"),
                "relatedModules": list(rec.get("relatedModules") or []),
                "sinceVersion": rec.get("sinceVersion"),
            }
        )

    validation = validate_metadata(meta, check_docs=True, check_api=True, repo_root=REPO_ROOT)
    return {
        "schemaVersion": meta.get("schemaVersion", METADATA_SCHEMA_VERSION),
        "packageVersion": meta.get("packageVersion"),
        "docsGroupCount": len(CATEGORIES),
        "liberPageCount": len(pages),
        "entryCount": len(rows),
        "validationOk": validation["ok"],
        "validationErrors": validation["errors"],
        "validationWarnings": validation["warnings"],
        "entries": rows,
    }


def _read_png_dimensions(path: Path) -> Tuple[int, int]:
    """Read PNG width & height directly from header (pure stdlib fallback)."""
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG file: {path}")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def _load_existing_asset_dims(path: Path) -> Dict[str, List[int]]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\})\s*;?", raw)
    if not m:
        return {}
    try:
        parsed = json.loads(m.group(1))
        if isinstance(parsed, dict):
            return {str(k): [int(v[0]), int(v[1])] for k, v in parsed.items() if isinstance(v, list) and len(v) == 2}
    except json.JSONDecodeError:
        return {}
    return {}


def sync_asset_dims(
    asset_dims_path: Path = ASSET_DIMS_PATH,
    liber_assets_dir: Path = LIBER_ASSETS_DIR,
) -> Dict[str, List[int]]:
    dims = _load_existing_asset_dims(asset_dims_path)
    assets_root = asset_dims_path.parent / "assets"

    # Remove stale liber entries that no longer exist on disk
    for key in list(dims.keys()):
        if key.startswith("assets/liber/"):
            target = asset_dims_path.parent / key
            if not target.exists():
                dims.pop(key, None)

    if liber_assets_dir.exists():
        for png in sorted(liber_assets_dir.glob("*.png")):
            rel = f"assets/liber/{png.name}"
            w, h = _read_png_dimensions(png)
            dims[rel] = [w, h]

    # Also update existing root-level assets/*.png dimensions when a local assets/ directory exists;
    # keep GIF entries and do not delete root keys absent in partial/temp-dir sync calls.
    if assets_root.is_dir():
        for png in sorted(assets_root.glob("*.png")):
            rel = f"assets/{png.name}"
            w, h = _read_png_dimensions(png)
            dims[rel] = [w, h]

    sorted_dims = {k: dims[k] for k in sorted(dims.keys())}
    content = f"window.ASSET_DIMS = {json.dumps(sorted_dims, ensure_ascii=False, indent=2)};\n"
    with open(asset_dims_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    return sorted_dims


def generate_screenshots(
    output_dir: Path = LIBER_ASSETS_DIR,
    *,
    width: int = 920,
    height: int = 560,
) -> List[Path]:
    """Render deterministic offscreen PNG screenshots from live Gallery preview widgets."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if os.name == "nt" and not os.environ.get("QT_QPA_FONTDIR"):
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        if win_fonts.exists():
            os.environ["QT_QPA_FONTDIR"] = str(win_fonts)

    from PySide6.QtCore import QSize
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets import Theme, resetDesignTokens, setTheme, setThemeColor
    from examples.liber_gallery.previews import create_preview_widget

    app = QApplication.instance() or QApplication([])
    if os.name == "nt":
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        loaded_families = []
        for fname in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "consola.ttf"):
            fpath = win_fonts / fname
            if fpath.exists():
                fid = QFontDatabase.addApplicationFont(str(fpath))
                if fid >= 0:
                    loaded_families.extend(QFontDatabase.applicationFontFamilies(fid))
        if loaded_families:
            preferred = next((f for f in loaded_families if "YaHei" in f), loaded_families[0])
            app.setFont(QFont(preferred, 10))
    resetDesignTokens()
    setTheme(Theme.LIGHT)
    setThemeColor("#009faa")

    output_dir.mkdir(parents=True, exist_ok=True)
    saved: List[Path] = []

    for item in CATALOG:
        eid = str(item["id"])
        fkey = str(item["previewFactory"])
        is_composite = bool(item.get("isComposite"))
        target_size = QSize(1120, 660) if is_composite else QSize(width, height)

        widget = create_preview_widget(fkey)
        try:
            widget.resize(target_size)
            widget.show()
            app.processEvents()
            app.processEvents()
            pixmap = widget.grab()
            out_path = output_dir / f"{eid}.png"
            pixmap.save(str(out_path), "PNG")
            saved.append(out_path)
        finally:
            cleanup = getattr(widget, "cleanup", None)
            if callable(cleanup):
                cleanup()
            else:
                shutdown = getattr(widget, "shutdown", None)
                if callable(shutdown):
                    shutdown()
            widget.close()
            widget.deleteLater()
            app.processEvents()

    return saved


def collect_gallery_summary(metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return a pure-Python summary of docs catalog counts, dev_metadata schema, and G1 nav counts."""
    from examples.liber_gallery.catalog import ALL_ENTRIES, OFFICIAL_DEMOS

    meta = metadata if metadata is not None else build_versioned_metadata(repo_root=REPO_ROOT)
    type_counts: Dict[str, int] = {}
    for rec in (meta.get("entries") or {}).values():
        tid = str(rec.get("typeId", ""))
        type_counts[tid] = type_counts.get(tid, 0) + 1

    summary: Dict[str, Any] = {
        "docsGroupCount": len(CATEGORIES),
        "liberEntryCount": len(CATALOG),
        "officialEntryCount": len(OFFICIAL_DEMOS),
        "totalEntryCount": len(ALL_ENTRIES),
        "originCounts": dict(meta.get("originCounts") or {}),
        "metadataSchemaVersion": meta.get("schemaVersion", METADATA_SCHEMA_VERSION),
        "packageVersion": meta.get("packageVersion"),
        "metadataFunctionalTypeCount": meta.get("functionalTypeCount"),
        "metadataNavItemCount": meta.get("navItemCount"),
        "typeIdCounts": dict(sorted(type_counts.items())),
        "navigationAvailable": False,
        "functionalTypeCount": None,
        "navItemCount": None,
    }
    try:
        from examples.liber_gallery import gallery_navigation as gnav

        types = getattr(gnav, "TYPES", None)
        items = getattr(gnav, "ITEMS", None)
        if isinstance(types, list) and isinstance(items, list):
            summary["navigationAvailable"] = True
            summary["functionalTypeCount"] = len(types)
            summary["navItemCount"] = len(items)
    except Exception:
        pass
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Sync Liber Gallery metadata & screenshots to docs/site/")
    parser.add_argument("--screenshots", action="store_true", help="Render offscreen PNG screenshots to docs/site/assets/liber/")
    parser.add_argument("--metadata-report", type=Path, default=None, help="Optionally write dev_metadata crossref JSON")
    args = parser.parse_args(argv)

    if args.screenshots:
        shots = generate_screenshots()
        print(f"Generated {len(shots)} screenshots in {LIBER_ASSETS_DIR}")

    meta = build_versioned_metadata(repo_root=REPO_ROOT)
    write_data_liber_js(metadata=meta)
    summary = collect_gallery_summary(metadata=meta)
    print(
        f"Wrote {DATA_LIBER_PATH} ({len(CATALOG)} catalog entries across {len(CATEGORIES)} docs groups; "
        f"{summary['totalEntryCount']} total desktop entries; dev_metadata v{summary['metadataSchemaVersion']})"
    )
    if summary["navigationAvailable"]:
        print(
            f"Detected desktop gallery_navigation: {summary['functionalTypeCount']} functional types, "
            f"{summary['navItemCount']} control items"
        )

    dims = sync_asset_dims()
    liber_count = sum(1 for k in dims if k.startswith("assets/liber/"))
    print(f"Synced {ASSET_DIMS_PATH} ({len(dims)} total entries, {liber_count} under assets/liber/)")

    if args.metadata_report is not None:
        crossref = build_metadata_crossref(metadata=meta)
        args.metadata_report.parent.mkdir(parents=True, exist_ok=True)
        args.metadata_report.write_text(
            json.dumps(crossref, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"Wrote metadata crossref report: {args.metadata_report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
