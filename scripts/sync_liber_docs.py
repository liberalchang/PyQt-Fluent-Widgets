# coding:utf-8
"""Synchronize Liber Gallery catalog metadata & screenshots to docs/site/.

Single source of truth: examples/liber_gallery/catalog.py

Usage (from repo root):
    python scripts/sync_liber_docs.py                 # generate docs/site/data-liber.js & sync existing asset dims
    python scripts/sync_liber_docs.py --screenshots   # also render offscreen Gallery PNG screenshots

Idempotent: repeated runs with the same catalog and PNGs produce byte-identical outputs.
"""

import argparse
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.liber_gallery.catalog import CATALOG, CATEGORIES

DOCS_SITE_DIR = REPO_ROOT / "docs" / "site"
DATA_LIBER_PATH = DOCS_SITE_DIR / "data-liber.js"
ASSET_DIMS_PATH = DOCS_SITE_DIR / "asset-dims.js"
LIBER_ASSETS_DIR = DOCS_SITE_DIR / "assets" / "liber"


def build_docs_liber_pages() -> List[Dict[str, object]]:
    """Transform single-source catalog entries into docs/site page schema."""
    pages: List[Dict[str, object]] = []

    # Overview landing page for topGroup="liber"
    overview_rows = []
    for cat in CATEGORIES:
        count = sum(1 for item in CATALOG if item["categoryId"] == cat["id"])
        overview_rows.append([cat["label"], str(count), cat["description"], f"`#/{cat['pageId']}`"])

    pages.append(
        {
            "id": "liber-gallery",
            "title": "Liber 组件总览（与 Gallery 同源）",
            "category": "组件总览",
            "topGroup": "liber",
            "module": "examples.liber_gallery.catalog",
            "importHint": "python examples/liber_gallery/main.py",
            "origin": "custom",
            "lead": "本分组由 `scripts/sync_liber_docs.py` 从单一元数据源 `examples/liber_gallery/catalog.py` 自动生成，与桌面 Gallery 共用组件元数据、代码示例和实拍截图。",
            "callout": {
                "type": "warn",
                "text": "本分组收录的 M1–M9 新增组件与统一 Gallery 当前位于 `PySide6` 源码分支，尚未发布至 PyPI `1.11.3.post1`；如需运行示例，请使用源码安装（`pip install -e .` 或 `pip install -e \".[full]\"`）。"
            },
            "sections": [
                {
                    "id": "categories",
                    "heading": "9 大分类索引",
                    "paragraphs": [
                        f"当前共收录 {len(CATEGORIES)} 个分类、{len(CATALOG)} 个示例（含 3 个优先改进控件与 2 张组合验证页）。"
                    ],
                    "table": {
                        "headers": ["分类", "示例数", "说明", "文档路由"],
                        "rows": overview_rows,
                    },
                },
                {
                    "id": "launch-gallery",
                    "heading": "启动桌面 Gallery",
                    "codeBlocks": [
                        {
                            "title": "从仓库根目录启动",
                            "lang": "shell",
                            "code": "python examples/liber_gallery/main.py\n# 或\npython -m examples.liber_gallery",
                        },
                        {
                            "title": "同步元数据与截图",
                            "lang": "shell",
                            "code": "python scripts/sync_liber_docs.py --screenshots",
                        },
                    ],
                },
            ],
        }
    )

    for cat in CATEGORIES:
        items = [item for item in CATALOG if item["categoryId"] == cat["id"]]
        widgets = []
        for item in items:
            api: Dict[str, str] = {
                "importPath": str(item["importPath"]),
                "signature": str(item["signature"]),
                "methods": str(item["methods"]),
                "signals": str(item["signals"]),
            }
            entry_doc: Dict[str, object] = {
                "id": str(item["id"]),
                "name": str(item["title"]),
                "origin": str(item.get("origin", "custom")),
                "summary": str(item["summary"]),
                "api": api,
                "keywords": str(item.get("keywords", "")),
                "code": str(item["code"]).rstrip("\n"),
                "codeKind": "snippet",
                "codeTitle": f"{item['title']} 示例",
            }
            extra_dep = str(item.get("extraDep", "")).strip()
            if extra_dep:
                entry_doc["extraDep"] = extra_dep
            shot = str(item.get("screenshot", "")).strip()
            if shot:
                entry_doc["images"] = [
                    {
                        "src": shot,
                        "alt": f"{item['title']} Gallery 实拍预览",
                        "caption": f"{item['title']}（Liber Gallery 离屏渲染）",
                    }
                ]
            widgets.append(entry_doc)

        pages.append(
            {
                "id": cat["pageId"],
                "title": f"{cat['label']}组件",
                "category": "组件总览",
                "topGroup": "liber",
                "module": "examples.liber_gallery.catalog",
                "importHint": f"python examples/liber_gallery/main.py  # 分类：{cat['label']}",
                "origin": "custom",
                "lead": cat["description"],
                "widgets": widgets,
            }
        )

    return pages


def write_data_liber_js(output_path: Path = DATA_LIBER_PATH) -> str:
    pages = build_docs_liber_pages()
    payload = json.dumps(pages, ensure_ascii=False, indent=2)
    content = (
        "// Auto-generated by scripts/sync_liber_docs.py from examples/liber_gallery/catalog.py\n"
        "// Do not edit manually; re-run the sync script after updating catalog.py.\n"
        f"window.DOCS_LIBER = {payload};\n"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8", newline="\n")
    return content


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

    sorted_dims = {k: dims[k] for k in sorted(dims.keys())}
    content = f"window.ASSET_DIMS = {json.dumps(sorted_dims, ensure_ascii=False, indent=2)};\n"
    asset_dims_path.write_text(content, encoding="utf-8", newline="\n")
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Sync Liber Gallery metadata & screenshots to docs/site/")
    parser.add_argument("--screenshots", action="store_true", help="Render offscreen PNG screenshots to docs/site/assets/liber/")
    args = parser.parse_args(argv)

    if args.screenshots:
        shots = generate_screenshots()
        print(f"Generated {len(shots)} screenshots in {LIBER_ASSETS_DIR}")

    write_data_liber_js()
    print(f"Wrote {DATA_LIBER_PATH} ({len(CATALOG)} catalog entries across {len(CATEGORIES)} categories)")

    dims = sync_asset_dims()
    liber_count = sum(1 for k in dims if k.startswith("assets/liber/"))
    print(f"Synced {ASSET_DIMS_PATH} ({len(dims)} total entries, {liber_count} under assets/liber/)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
