# coding: utf-8
"""M29.1 release candidate version consistency, traceability, and matrix honesty tests."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
SETUP_PY = REPO_ROOT / "setup.py"
MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"

for _p in (str(REPO_ROOT), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_and_verify_wheel as wheel_tool  # noqa: E402
import verify_m29_release_candidate as rc_tool  # noqa: E402


def _parse_post_version(ver: str) -> tuple[int, int, int, int]:
    """Parse X.Y.Z(.postN)? into a comparable tuple."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\.post(\d+))?", ver.strip())
    if not m:
        raise AssertionError(f"Unexpected version format: {ver!r}")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4) or 0))


def _read_setup_version_static(setup_path: Path) -> str:
    """Invoke setup.py's static _read_version() without executing setup()."""
    source = setup_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(setup_path))
    reader_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_read_version"),
        None,
    )
    if reader_node is None:
        raise AssertionError("setup.py missing _read_version()")
    mod = ast.Module(body=[reader_node], type_ignores=[])
    ns: dict[str, object] = {"__file__": str(setup_path), "ast": ast, "Path": Path}
    exec(compile(mod, str(setup_path), "exec"), ns)
    return str(ns["_read_version"]())


def _create_synthetic_wheel(
    dest: Path,
    version: str,
    *,
    include_py_typed: bool = True,
    include_m27: bool = True,
    include_m28: bool = True,
    include_qrc: bool = True,
    eol: str = "\n",
) -> Path:
    metadata = eol.join([
        "Metadata-Version: 2.1",
        "Name: PySide6-Fluent-Widgets-Liber",
        f"Version: {version}",
        "Requires-Python: >=3.9",
        "Requires-Dist: PySide6>=6.5.0",
        "Requires-Dist: PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
        "Requires-Dist: darkdetect",
        "",
        "Body line that must not be parsed as headers.",
        "Requires-Dist: ignored-body-dep",
        "Version: 0.0.0.stale",
    ]) + eol

    with zipfile.ZipFile(dest, "w") as zf:
        zf.writestr(f"pyside6_fluent_widgets_liber-{version}.dist-info/METADATA", metadata)
        zf.writestr("qfluentwidgets/__init__.py", "")
        zf.writestr("qfluentwidgets/_version.py", f'__version__ = "{version}"{eol}')
        if include_py_typed:
            zf.writestr("qfluentwidgets/py.typed", "")
        if include_qrc:
            zf.writestr("qfluentwidgets/_rc/resource.py", "")
            zf.writestr("qfluentwidgets/hybrid/resource_qml.py", "")
        if include_m27:
            for subpkg in rc_tool.M27_SUBPACKAGES:
                zf.writestr(f"{subpkg}/__init__.py", "")
        if include_m28:
            for mod in rc_tool.M28_MODULES:
                zf.writestr(mod, "")
    return dest


class TestM29VersionConsistency(unittest.TestCase):
    """Static version consistency checks across source, setup.py, and API manifest."""

    def test_static_versions_match_and_bump_past_post5(self):
        version_py = rc_tool.read_static_version(REPO_ROOT)
        setup_ver = _read_setup_version_static(SETUP_PY)
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        manifest_ver = manifest["packageVersion"]

        self.assertEqual(version_py, "1.11.3.post6")
        self.assertEqual(setup_ver, version_py)
        self.assertEqual(manifest_ver, version_py)
        self.assertGreater(
            _parse_post_version(version_py),
            _parse_post_version("1.11.3.post5"),
        )
        # Ensure manifest counts/schema were not disturbed.
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["summary"]["topLevelAllCount"], 731)
        self.assertEqual(len(manifest["topLevel"]), 731)
        self.assertEqual(len(manifest["vispyAssets"]["identityRequired"]), 27)


class TestM29WheelAndDigest(unittest.TestCase):
    """SHA-256 determinism and wheel artifact inspection checks."""

    def test_compute_sha256_is_deterministic(self):
        with tempfile.TemporaryDirectory(prefix="qfw_m29_sha_") as tmp:
            sample = Path(tmp) / "artifact.bin"
            payload = b"qfluentwidgets-m29-deterministic-payload"
            sample.write_bytes(payload)
            expected = hashlib.sha256(payload).hexdigest()
            self.assertEqual(rc_tool.compute_sha256(sample), expected)
            self.assertEqual(rc_tool.compute_sha256(sample), expected)

    def test_inspect_wheel_accepts_valid_and_rejects_stale_version(self):
        with tempfile.TemporaryDirectory(prefix="qfw_m29_syn_") as tmp:
            tmp_path = Path(tmp)
            valid_whl = _create_synthetic_wheel(
                tmp_path / "valid.whl",
                "1.11.3.post6",
                eol="\r\n",
            )
            info = rc_tool.inspect_wheel_artifact(valid_whl, expected_version="1.11.3.post6")
            self.assertTrue(info["ok"], info)
            self.assertTrue(info["versionMatches"])
            self.assertEqual(info["version"], "1.11.3.post6")
            self.assertEqual(info["requiresPython"], ">=3.9")
            self.assertEqual(
                info["requiresDist"],
                [
                    "PySide6>=6.5.0",
                    "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
                    "darkdetect",
                ],
            )
            self.assertTrue(info["hasPyTyped"])
            self.assertTrue(info["hasM27Subpackages"])
            self.assertTrue(info["hasM28Modules"])
            self.assertGreater(info["pythonFileCount"], 0)
            self.assertGreater(info["totalFileCount"], info["pythonFileCount"])
            self.assertEqual(info["sizeBytes"], valid_whl.stat().st_size)
            self.assertEqual(info["sha256"], rc_tool.compute_sha256(valid_whl))

            stale_whl = _create_synthetic_wheel(
                tmp_path / "stale.whl",
                "1.11.3.post5",
            )
            stale_info = rc_tool.inspect_wheel_artifact(stale_whl, expected_version="1.11.3.post6")
            self.assertFalse(stale_info["ok"])
            self.assertFalse(stale_info["versionMatches"])
            self.assertEqual(stale_info["version"], "1.11.3.post5")
            self.assertTrue(any("version mismatch" in err for err in stale_info["errors"]))

            missing_layout_whl = _create_synthetic_wheel(
                tmp_path / "missing_layout.whl",
                "1.11.3.post6",
                include_py_typed=False,
                include_m27=False,
                include_m28=False,
            )
            missing_info = rc_tool.inspect_wheel_artifact(
                missing_layout_whl,
                expected_version="1.11.3.post6",
            )
            self.assertFalse(missing_info["ok"])
            self.assertFalse(missing_info["hasPyTyped"])
            self.assertFalse(missing_info["hasM27Subpackages"])
            self.assertFalse(missing_info["hasM28Modules"])


class TestM29MatrixHonestyAndSanitization(unittest.TestCase):
    """Platform matrix honesty, unverified boundaries, and path sanitization."""

    def test_platform_matrix_marks_only_exact_verified_cell_as_passed(self):
        matrix = rc_tool.build_platform_matrix_template(
            local_results=[
                {
                    "os": "Windows",
                    "pythonVersion": "3.11.9",
                    "profile": "slim",
                    "status": "passed",
                    "pyside6Version": "6.12.1",
                }
            ]
        )
        self.assertEqual(len(matrix), 2 * 4 * 2)

        passed_cells = [row for row in matrix if row["status"] == "passed"]
        self.assertEqual(len(passed_cells), 1)
        self.assertEqual(passed_cells[0]["os"], "Windows")
        self.assertEqual(passed_cells[0]["pythonVersion"], "3.11")
        self.assertEqual(passed_cells[0]["profile"], "slim")

        # Never borrow results across OS, Python version, or profile.
        by_key = {(r["os"], r["pythonVersion"], r["profile"]): r["status"] for r in matrix}
        self.assertEqual(by_key[("Windows", "3.11", "full")], "ci_configured_pending")
        self.assertEqual(by_key[("Windows", "3.12", "slim")], "ci_configured_pending")
        self.assertEqual(by_key[("Windows", "3.9", "slim")], "untested")
        self.assertEqual(by_key[("Windows", "3.13", "slim")], "untested")
        self.assertEqual(by_key[("Ubuntu", "3.11", "slim")], "ci_configured_pending")
        self.assertEqual(by_key[("Ubuntu", "3.9", "slim")], "untested")
        self.assertNotIn("macOS", {r["os"] for r in matrix})

        expected_boundaries = {
            "python_3_9_qt_6_5_minimum_combo",
            "ubuntu_github_actions_remote",
            "macos_native",
            "narrator_nvda_live_audio",
            "physical_keyboard_ime_candidate_window",
            "physical_multi_monitor_mixed_dpi_drag",
            "inno_setup_installer_e2e",
        }
        self.assertTrue(expected_boundaries.issubset(set(rc_tool.UNVERIFIED_BOUNDARIES)))

    def test_sanitize_value_strips_local_drive_and_home_paths(self):
        sample = {
            "repoFile": str(REPO_ROOT / "build" / "m29_rc" / "pkg.whl"),
            "winPath": r"C:\Users\alice\Downloads\pkg.whl",
            "altWinPath": "D:/venvs/py311/Scripts/python.exe",
            "macPath": "/Users/alice/projects/repo/output.json",
            "linuxPath": "/home/bob/work/report.json",
            "embedded": r"failed reading C:\Users\alice\secret.txt and /home/bob/data.log",
            "homePath": str(Path.home() / "private" / "file.txt"),
            "url": "https://example.com/PyQt-Fluent-Widgets",
        }
        sanitized = rc_tool.sanitize_value(sample, repo_root=REPO_ROOT)
        serialized = json.dumps(sanitized, ensure_ascii=False)

        self.assertEqual(sanitized["repoFile"], "build/m29_rc/pkg.whl")
        self.assertEqual(sanitized["url"], "https://example.com/PyQt-Fluent-Widgets")
        self.assertNotRegex(serialized, r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]")
        self.assertNotIn("/Users/", serialized)
        self.assertNotIn("/home/", serialized)
        self.assertNotIn(str(Path.home()), serialized)
        self.assertNotIn(Path.home().as_posix(), serialized)


class TestM29WorkingTreeWheelDryRun(unittest.TestCase):
    """Real working-tree wheel build verification confirming M27/M28 & py.typed."""

    def test_working_tree_wheel_contains_py_typed_m27_and_m28(self):
        if importlib.util.find_spec("build") is None:
            self.skipTest("build package not installed; skipping working-tree wheel build")

        expected_version = rc_tool.read_static_version(REPO_ROOT)
        with tempfile.TemporaryDirectory(prefix="qfw_m29_wt_whl_") as tmp:
            wheel_path, _provenance = wheel_tool.build_wheel(
                out_dir=Path(tmp),
                from_git=False,
                no_isolation=True,
            )
            info = rc_tool.inspect_wheel_artifact(wheel_path, expected_version=expected_version)
            self.assertTrue(info["ok"], json.dumps(info, ensure_ascii=False, indent=2))
            self.assertEqual(info["version"], expected_version)
            self.assertTrue(info["hasPyTyped"])
            self.assertTrue(info["hasM27Subpackages"])
            self.assertTrue(info["hasM28Modules"])
            self.assertTrue(info["hasMainQrc"])
            self.assertTrue(info["hasHybridQrc"])

            manifest = rc_tool.build_release_candidate_manifest(
                repo_root=REPO_ROOT,
                working_tree=True,
                wheel_path=wheel_path,
                verify_resources=False,
                verify_links=False,
            )
            serialized = json.dumps(manifest, ensure_ascii=False)
            self.assertTrue(manifest["ok"])
            self.assertEqual(manifest["packageVersion"], expected_version)
            self.assertEqual(manifest["wheel"]["sha256"], info["sha256"])
            self.assertNotRegex(serialized, r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]")
            self.assertNotIn("/Users/", serialized)
            self.assertNotIn("/home/", serialized)


if __name__ == "__main__":
    unittest.main(verbosity=2)
