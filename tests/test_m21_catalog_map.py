# coding:utf-8
"""M21 regression tests for the unified 294-item runtime catalog & documentation map."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.liber_gallery import gallery_navigation as nav
from examples.liber_gallery.catalog import ALL_ENTRIES
from examples.liber_gallery.dev_metadata import (
    DEFAULT_API_MANIFEST_PATH,
    VALID_KINDS,
    VALID_ORIGINS,
    VALID_TYPE_IDS,
    build_runtime_catalog_map,
    build_versioned_metadata,
    validate_runtime_catalog_map,
)
from scripts.m17_devtools import run_validate


class TestM21RuntimeCatalogMapPure(unittest.TestCase):
    def test_pure_python_import_and_build_without_qt_or_heavy_deps(self):
        code = (
            "import sys\n"
            "from examples.liber_gallery.dev_metadata import (\n"
            "    build_runtime_catalog_map,\n"
            "    validate_runtime_catalog_map,\n"
            ")\n"
            "rmap = build_runtime_catalog_map()\n"
            "rep = validate_runtime_catalog_map(rmap)\n"
            "assert rmap['totalItems'] == 294, rmap['totalItems']\n"
            "assert rep['ok'], rep['errors']\n"
            "for mod in ('PySide6', 'numpy', 'vispy', 'scipy', 'OpenGL'):\n"
            "    assert mod not in sys.modules, f'unexpected import: {mod}'\n"
            "print('PURE_M21_OK')\n"
        )
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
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
        self.assertIn("PURE_M21_OK", proc.stdout)

    def test_all_294_runtime_items_mapped_and_verified(self):
        meta = build_versioned_metadata(repo_root=REPO_ROOT)
        self.assertEqual(meta["entryCount"], 53)
        self.assertEqual(meta["navItemCount"], 69)

        rmap = build_runtime_catalog_map(metadata=meta, repo_root=REPO_ROOT)
        self.assertEqual(rmap["totalItems"], 294)
        self.assertEqual(len(nav.ITEMS), 294)
        self.assertEqual(rmap["parentEntryCount"], len(ALL_ENTRIES))
        self.assertEqual(rmap["devMetadataNavCount"], 69)

        entries_by_id = {str(e["id"]): e for e in ALL_ENTRIES}
        seen_ids = set()
        for rec in rmap["items"]:
            iid = rec["itemId"]
            self.assertTrue(iid)
            self.assertNotIn(iid, seen_ids, f"duplicate itemId: {iid}")
            seen_ids.add(iid)

            self.assertTrue(rec["displayName"])
            self.assertIn(rec["kind"], VALID_KINDS)
            self.assertIn(rec["origin"], VALID_ORIGINS)
            self.assertIn(rec["typeId"], VALID_TYPE_IDS)

            peid = rec["parentEntryId"]
            self.assertIn(peid, entries_by_id, f"{iid}: unknown parentEntryId {peid}")
            self.assertEqual(rec["origin"], entries_by_id[peid]["origin"])
            self.assertTrue(rec["inDevMetadataEntries"])

            parent = rec["parent"]
            self.assertEqual(parent["entryId"], peid)
            self.assertTrue(parent["displayName"])
            self.assertTrue(parent["routeKey"])
            self.assertTrue((REPO_ROOT / parent["demoFile"]).is_file(), f"{iid}: missing {parent['demoFile']}")

            self.assertTrue(rec["publicClass"], f"{iid}: missing publicClass")
            self.assertTrue(rec["publicClasses"], f"{iid}: missing publicClasses")
            self.assertTrue(rec["importPath"], f"{iid}: missing importPath")
            self.assertTrue(rec["module"], f"{iid}: missing module")

            self.assertTrue(rec["docsPages"], f"{iid}: missing docsPages")
            for dp in rec["docsPages"]:
                self.assertTrue((REPO_ROOT / dp).is_file(), f"{iid}: missing docs page {dp}")

            self.assertTrue(rec["testModules"], f"{iid}: missing testModules")
            for tm in rec["testModules"]:
                self.assertTrue((REPO_ROOT / tm).is_file(), f"{iid}: missing test module {tm}")

            pt = rec["previewTarget"]
            self.assertIn(pt["mode"], ("split_target", "parent_factory"))
            self.assertTrue(pt["factoryModule"])
            self.assertTrue(pt["previewFactory"])

        rep = validate_runtime_catalog_map(
            rmap,
            manifest_path=DEFAULT_API_MANIFEST_PATH,
            repo_root=REPO_ROOT,
        )
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(rep["errors"], [])
        self.assertEqual(rep["warnings"], [])
        self.assertEqual(rep["totalItems"], 294)
        self.assertEqual(rep["parentCoveredCount"], 294)
        self.assertEqual(rep["parentCoverage"], "294/294")
        self.assertEqual(rep["docsCoveredCount"], 294)
        self.assertEqual(rep["docsCoverage"], "294/294")
        self.assertEqual(rep["testCoveredCount"], 294)
        self.assertEqual(rep["testCoverage"], "294/294")
        self.assertEqual(rep["apiVerifiedCount"], 294)
        self.assertEqual(rep["apiCoverage"], "294/294")
        self.assertEqual(rep["uniqueParentEntriesCovered"], len(ALL_ENTRIES))
        self.assertGreater(rep["uniqueDocsPages"], 20)
        self.assertGreater(rep["uniqueTestModules"], 20)

    def test_validator_catches_injected_anomalies(self):
        base = build_runtime_catalog_map(repo_root=REPO_ROOT)
        bad = copy.deepcopy(base)
        bad["items"].append(copy.deepcopy(bad["items"][0]))  # duplicate itemId
        bad["items"][1]["parentEntryId"] = "nonexistent-parent"
        bad["items"][2]["parent"]["demoFile"] = "examples/no_such_demo.py"
        bad["items"][3]["docsPages"] = ["docs/site/pages/does-not-exist.html"]
        bad["items"][4]["testModules"] = ["tests/test_does_not_exist.py"]
        bad["items"][5]["importPath"] = "from qfluentwidgets import NonExistentM21PublicClass"
        bad["items"][5]["publicClass"] = "NonExistentM21PublicClass"

        rep = validate_runtime_catalog_map(bad, repo_root=REPO_ROOT)
        self.assertFalse(rep["ok"])
        joined = "\n".join(rep["errors"])
        self.assertIn("duplicate runtime itemId", joined)
        self.assertIn("invalid or missing parentEntryId", joined)
        self.assertIn("missing parent demoFile", joined)
        self.assertIn("missing docs page", joined)
        self.assertIn("missing test module", joined)
        self.assertIn("NonExistentM21PublicClass", joined)


class TestM21RuntimePreviewsAndCLI(unittest.TestCase):
    def test_all_294_runtime_previews_resolve_without_fallback_error(self):
        code = (
            "import json\n"
            "from examples.liber_gallery.dev_metadata import verify_runtime_previews\n"
            "rep = verify_runtime_previews()\n"
            "print('__M21_PREVIEW_JSON__=' + json.dumps(rep, ensure_ascii=False))\n"
        )
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT)
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        marker = "__M21_PREVIEW_JSON__="
        payload_line = next(
            (ln[len(marker):] for ln in proc.stdout.splitlines() if ln.startswith(marker)),
            "",
        )
        self.assertTrue(payload_line, f"Missing preview report output:\n{proc.stdout}\n{proc.stderr}")
        report = json.loads(payload_line)
        self.assertEqual(report["totalItems"], 294)
        self.assertEqual(report["failedCount"], 0, [r for r in report["results"] if not r["ok"]][:10])
        self.assertEqual(
            report["fallbackErrorCount"],
            0,
            [r for r in report["results"] if r["fallbackError"]][:10],
        )
        self.assertEqual(report["passedCount"], 294)
        self.assertTrue(report["ok"])

        seen = {r["itemId"] for r in report["results"]}
        self.assertEqual(seen, {i["itemId"] for i in nav.ITEMS})

    def test_validate_helper_includes_runtime_catalog_section(self):
        report = run_validate(repo_root=REPO_ROOT)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["warnings"], [])
        self.assertIn("runtimeCatalog", report)
        rc = report["runtimeCatalog"]
        self.assertTrue(rc["ok"])
        self.assertEqual(rc["totalItems"], 294)
        self.assertEqual(rc["parentCoverage"], "294/294")
        self.assertEqual(rc["docsCoverage"], "294/294")
        self.assertEqual(rc["testCoverage"], "294/294")
        self.assertEqual(rc["apiCoverage"], "294/294")

    def test_cli_validate_catalog_map_and_docs_check(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT)
        script = str(REPO_ROOT / "scripts" / "m17_devtools.py")

        with tempfile.TemporaryDirectory(prefix="m21_cli_") as tmp:
            map_out = Path(tmp) / "catalog-map.json"

            # 1) validate
            p_val = subprocess.run(
                [sys.executable, "-B", script, "validate"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(p_val.returncode, 0, p_val.stderr + p_val.stdout)
            val_data = json.loads(p_val.stdout)
            self.assertTrue(val_data["ok"])
            self.assertEqual(val_data["runtimeCatalog"]["totalItems"], 294)
            self.assertEqual(val_data["runtimeCatalog"]["parentCoverage"], "294/294")

            # 2) catalog-map --json --output <path> --verify-previews
            p_map = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    script,
                    "catalog-map",
                    "--json",
                    "--output",
                    str(map_out),
                    "--verify-previews",
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=180,
                check=False,
            )
            self.assertEqual(p_map.returncode, 0, p_map.stderr + p_map.stdout)
            self.assertTrue(map_out.is_file())
            map_data = json.loads(map_out.read_text(encoding="utf-8"))
            self.assertTrue(map_data["ok"])
            self.assertEqual(map_data["totalItems"], 294)
            self.assertEqual(len(map_data["items"]), 294)
            self.assertEqual(map_data["validation"]["parentCoverage"], "294/294")
            pv = map_data["previewVerification"]
            self.assertTrue(pv["ok"])
            self.assertEqual(pv["totalItems"], 294)
            self.assertEqual(pv["passedCount"], 294)
            self.assertEqual(pv["failedCount"], 0)
            self.assertEqual(pv["fallbackErrorCount"], 0)

            # 3) docs-check
            p_doc = subprocess.run(
                [sys.executable, "-B", script, "docs-check"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(p_doc.returncode, 0, p_doc.stderr + p_doc.stdout)
            doc_data = json.loads(p_doc.stdout)
            self.assertTrue(doc_data["ok"])


if __name__ == "__main__":
    unittest.main()
