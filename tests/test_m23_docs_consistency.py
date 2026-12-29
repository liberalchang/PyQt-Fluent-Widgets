# coding:utf-8
"""M23 documentation consistency tests for compatibility matrix and upgrade guide."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import sys
import unittest
from urllib.parse import unquote

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.m17_devtools import run_docs_check

VERSION_FILE = REPO_ROOT / "qfluentwidgets" / "_version.py"
MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"
COMPAT_DOC = REPO_ROOT / "docs" / "设计文档" / "M17长期支持与兼容矩阵.md"
UPGRADE_DOC = REPO_ROOT / "docs" / "设计文档" / "升级指南.md"

_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _read_static_version() -> str:
    tree = ast.parse(VERSION_FILE.read_text(encoding="utf-8"), filename=str(VERSION_FILE))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
    raise AssertionError(f"Could not read __version__ from {VERSION_FILE}")


def _extract_relative_links(md_text: str) -> list[str]:
    cleaned = _FENCED_CODE_RE.sub("", md_text)
    cleaned = _INLINE_CODE_RE.sub("", cleaned)
    links: list[str] = []
    for match in _MD_LINK_RE.finditer(cleaned):
        raw_target = match.group(1).strip()
        if not raw_target:
            continue
        # Drop optional markdown link title, e.g. path "title"
        target = raw_target.split(maxsplit=1)[0].strip("<>")
        if target.startswith(("#", "http://", "https://", "mailto:", "data:")):
            continue
        target = target.split("#", 1)[0].split("?", 1)[0]
        if target:
            links.append(unquote(target))
    return links


class TestM23DocsConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.version = _read_static_version()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_01_docs_exist_and_utf8_readable(self) -> None:
        for doc in (COMPAT_DOC, UPGRADE_DOC):
            self.assertTrue(doc.is_file(), f"Missing doc: {doc}")
            text = doc.read_text(encoding="utf-8")
            self.assertGreater(len(text.strip()), 200, f"Doc appears unexpectedly short: {doc}")

    def test_02_version_and_frameless_package_alignment(self) -> None:
        for doc in (COMPAT_DOC, UPGRADE_DOC):
            text = doc.read_text(encoding="utf-8")
            self.assertIn(
                self.version,
                text,
                f"{doc.name} does not mention static version {self.version}",
            )
            self.assertIn(
                "PySide6-Frameless-Window-Liber",
                text,
                f"{doc.name} does not mention PySide6-Frameless-Window-Liber",
            )

    def test_03_compat_matrix_matches_manifest_and_untested_boundaries(self) -> None:
        text = COMPAT_DOC.read_text(encoding="utf-8")
        summary = self.manifest["summary"]
        top_level_count = summary["topLevelAllCount"]
        stability_counts = summary["stabilityCounts"]

        self.assertEqual(top_level_count, len(self.manifest["topLevel"]))
        self.assertIn(str(top_level_count), text, f"Missing top-level API count {top_level_count}")

        for tier in ("public", "compat_alias", "legacy_review"):
            count = stability_counts[tier]
            pattern = rf"`{re.escape(tier)}`[^\n]*\b{count}\b"
            self.assertRegex(
                text,
                pattern,
                f"Expected tier '{tier}' with exact count {count} in {COMPAT_DOC.name}",
            )

        required_boundaries = (
            "macOS",
            "Narrator",
            "NVDA",
            "物理双屏",
            "混合 DPI",
            "Nuitka",
            "Inno Setup",
        )
        for keyword in required_boundaries:
            self.assertIn(
                keyword,
                text,
                f"Missing untested boundary keyword '{keyword}' in {COMPAT_DOC.name}",
            )

    def test_04_relative_markdown_links_resolve(self) -> None:
        repo_resolved = REPO_ROOT.resolve()
        for doc in (COMPAT_DOC, UPGRADE_DOC):
            text = doc.read_text(encoding="utf-8")
            links = _extract_relative_links(text)
            self.assertGreater(len(links), 0, f"Expected relative links in {doc.name}")
            broken: list[str] = []
            for target in links:
                resolved = (doc.parent / target).resolve()
                if not resolved.is_relative_to(repo_resolved) or not resolved.exists():
                    broken.append(target)
            self.assertEqual(
                broken,
                [],
                f"Broken relative markdown links in {doc.name}: {broken}",
            )

    def test_05_m17_docs_check_passes(self) -> None:
        report = run_docs_check()
        self.assertTrue(report.get("ok"), f"m17_devtools docs-check failed: {report}")
        self.assertEqual(report.get("brokenLinkCount"), 0, f"Broken links reported: {report}")


if __name__ == "__main__":
    unittest.main()
