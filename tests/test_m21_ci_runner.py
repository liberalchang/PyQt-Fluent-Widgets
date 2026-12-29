# coding:utf-8
"""Deterministic regression tests for M21 CI workflow and structured test runner."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Any, Dict, List, Tuple

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNNER_SCRIPT = REPO_ROOT / "scripts" / "run_test_suites.py"
WORKFLOW_FILE = REPO_ROOT / ".github" / "workflows" / "tests.yml"
TESTS_DIR = REPO_ROOT / "tests"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_yaml(path: Path) -> Dict[str, Any]:
    """Parse YAML using PyYAML if installed, or a strict stdlib YAML subset parser."""
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
        if not isinstance(data, dict):
            raise AssertionError(f"Expected mapping root in {path}")
        return data
    except ModuleNotFoundError:
        return _parse_yaml_subset(text, source=str(path))


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            if idx == 0 or line[idx - 1] != "\\":
                in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "":
        return None
    if val in ("true", "True"):
        return True
    if val in ("false", "False"):
        return False
    if val in ("null", "~"):
        return None
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(part) for part in inner.split(",")]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def _parse_yaml_subset(text: str, *, source: str) -> Dict[str, Any]:
    """Strict indentation-aware subset parser validating GitHub Actions workflow YAML."""
    raw_lines = text.splitlines()
    tokens: List[Tuple[int, str, int]] = []
    i = 0
    while i < len(raw_lines):
        line_no = i + 1
        line = raw_lines[i]
        if "\t" in line:
            raise AssertionError(f"{source}:{line_no}: tab character not allowed in YAML")
        stripped = _strip_yaml_comment(line)
        if not stripped.strip():
            i += 1
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        content = stripped.lstrip(" ")
        tokens.append((indent, content, line_no))
        # Skip literal/folded block scalar payloads after validating greater indentation.
        if content.endswith("|") or content.endswith(">"):
            i += 1
            while i < len(raw_lines):
                bl = raw_lines[i]
                if not bl.strip():
                    i += 1
                    continue
                b_indent = len(bl) - len(bl.lstrip(" "))
                if b_indent <= indent:
                    break
                i += 1
            continue
        i += 1

    def parse_block(pos: int, expected_indent: int) -> Tuple[Any, int]:
        if pos >= len(tokens):
            return None, pos
        first_indent, first_content, _ = tokens[pos]
        if first_content.startswith("- ") or first_content == "-":
            items: List[Any] = []
            while pos < len(tokens):
                ind, content, lno = tokens[pos]
                if ind < expected_indent:
                    break
                if ind > expected_indent:
                    raise AssertionError(f"{source}:{lno}: unexpected indentation {ind} > {expected_indent}")
                if not (content.startswith("- ") or content == "-"):
                    break
                rest = content[2:].strip() if content.startswith("- ") else ""
                if not rest:
                    pos += 1
                    if pos < len(tokens) and tokens[pos][0] > ind:
                        child, pos = parse_block(pos, tokens[pos][0])
                        items.append(child)
                    else:
                        items.append(None)
                elif ":" in rest and not (rest.startswith('"') or rest.startswith("'")):
                    k, v = rest.split(":", 1)
                    k = k.strip()
                    v = v.strip()
                    entry: Dict[str, Any] = {}
                    pos += 1
                    if v in ("|", ">"):
                        entry[k] = ""
                    elif v == "":
                        if pos < len(tokens) and tokens[pos][0] > ind:
                            child, pos = parse_block(pos, tokens[pos][0])
                            entry[k] = child
                        else:
                            entry[k] = None
                    else:
                        entry[k] = _parse_yaml_scalar(v)
                    # Attach any sibling mapping keys indented under this list item.
                    if pos < len(tokens) and tokens[pos][0] > ind:
                        extra_indent = tokens[pos][0]
                        extra, pos = parse_block(pos, extra_indent)
                        if isinstance(extra, dict):
                            entry.update(extra)
                    items.append(entry)
                else:
                    items.append(_parse_yaml_scalar(rest))
                    pos += 1
            return items, pos

        mapping: Dict[str, Any] = {}
        while pos < len(tokens):
            ind, content, lno = tokens[pos]
            if ind < expected_indent:
                break
            if ind > expected_indent:
                raise AssertionError(f"{source}:{lno}: unexpected indentation {ind} > {expected_indent}")
            if content.startswith("- ") or content == "-":
                break
            if ":" not in content:
                raise AssertionError(f"{source}:{lno}: expected ':' in mapping entry: {content!r}")
            k, v = content.split(":", 1)
            key = k.strip().strip('"').strip("'")
            if key in mapping:
                raise AssertionError(f"{source}:{lno}: duplicate YAML key {key!r}")
            val = v.strip()
            pos += 1
            if val in ("|", ">"):
                mapping[key] = ""
            elif val == "":
                if pos < len(tokens) and tokens[pos][0] > ind:
                    child, pos = parse_block(pos, tokens[pos][0])
                    mapping[key] = child
                else:
                    mapping[key] = None
            else:
                mapping[key] = _parse_yaml_scalar(val)
        return mapping, pos

    parsed, end_pos = parse_block(0, tokens[0][0])
    if end_pos != len(tokens):
        raise AssertionError(f"{source}: trailing unparsed YAML tokens at index {end_pos}")
    if not isinstance(parsed, dict):
        raise AssertionError(f"{source}: root YAML node must be a mapping")
    return parsed


def _run_runner(args: List[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-B", "-X", "faulthandler", str(RUNNER_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


def _write_synthetic_suite(directory: Path, name: str, body: str) -> Path:
    path = directory / name
    path.write_text(body, encoding="utf-8")
    return path


class TestM21StructuredRunner(unittest.TestCase):
    """Deterministically verify all 5 runner status classifications via synthetic suites."""

    def test_all_five_status_classifications(self):
        with tempfile.TemporaryDirectory(prefix="m21-runner-") as tmp:
            tmp_dir = Path(tmp)
            suites_dir = tmp_dir / "suites"
            suites_dir.mkdir()
            report_json = tmp_dir / "report.json"

            _write_synthetic_suite(
                suites_dir,
                "test_syn_pass.py",
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual(2 + 2, 4)\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_syn_skip.py",
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n"
                "    @unittest.skip('synthetic skip reason')\n"
                "    def test_skipped(self):\n"
                "        self.fail('should not run')\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_syn_fail.py",
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_boom(self):\n"
                "        self.fail('deterministic assertion failure')\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_syn_crash_win.py",
                "import os, sys, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_heap_corrupt(self):\n"
                "        # Windows os._exit takes signed 32-bit C int; -1073740940 == 0xC0000374 (3221226356).\n"
                "        os._exit(-1073740940 if sys.platform == 'win32' else 134)\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_syn_crash_sigsegv.py",
                "import os, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_sigsegv(self):\n"
                "        os._exit(139)\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_syn_timeout.py",
                "import time, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_hang(self):\n"
                "        time.sleep(5)\n",
            )

            proc = _run_runner(
                [
                    "--tests-dir",
                    str(suites_dir),
                    "--modules",
                    "test_syn_pass.py",
                    "test_syn_skip.py",
                    "test_syn_fail.py",
                    "test_syn_crash_win.py",
                    "test_syn_crash_sigsegv.py",
                    "test_syn_timeout.py",
                    "--timeout",
                    "1",
                    "--output",
                    str(report_json),
                ]
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertTrue(report_json.is_file(), proc.stdout + proc.stderr)

            report = json.loads(report_json.read_text(encoding="utf-8"))
            by_name = {item["suite"]: item for item in report["suites"]}

            self.assertEqual(by_name["test_syn_pass.py"]["status"], "passed")
            self.assertEqual(by_name["test_syn_pass.py"]["count"], 1)
            self.assertEqual(by_name["test_syn_pass.py"]["skipped"], 0)

            self.assertEqual(by_name["test_syn_skip.py"]["status"], "passed_with_skips")
            self.assertEqual(by_name["test_syn_skip.py"]["count"], 2)
            self.assertEqual(by_name["test_syn_skip.py"]["skipped"], 1)
            self.assertIn("synthetic skip reason", by_name["test_syn_skip.py"]["skip_reasons"])

            self.assertEqual(by_name["test_syn_fail.py"]["status"], "assertion_failure")
            self.assertEqual(by_name["test_syn_fail.py"]["count"], 1)

            self.assertEqual(by_name["test_syn_crash_win.py"]["status"], "crash")
            if sys.platform == "win32":
                self.assertEqual(by_name["test_syn_crash_win.py"]["exit_code"], 3221226356)
            else:
                self.assertEqual(by_name["test_syn_crash_win.py"]["exit_code"], 134)

            self.assertEqual(by_name["test_syn_crash_sigsegv.py"]["status"], "crash")
            self.assertEqual(by_name["test_syn_crash_sigsegv.py"]["exit_code"], 139)

            self.assertEqual(by_name["test_syn_timeout.py"]["status"], "timeout")
            self.assertIsNone(by_name["test_syn_timeout.py"]["exit_code"])

            summary = report["summary"]
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["passed_with_skips"], 1)
            self.assertEqual(summary["total_skipped"], 1)
            self.assertEqual(summary["assertion_failure"], 1)
            self.assertEqual(summary["crash"], 2)
            self.assertEqual(summary["timeout"], 1)
            self.assertFalse(summary["ok"])

    def test_fail_fast_and_dir_output(self):
        with tempfile.TemporaryDirectory(prefix="m21-ff-") as tmp:
            tmp_dir = Path(tmp)
            suites_dir = tmp_dir / "suites"
            suites_dir.mkdir()
            out_dir = tmp_dir / "reports"

            _write_synthetic_suite(
                suites_dir,
                "test_ff_1_fail.py",
                "import unittest\nclass T(unittest.TestCase):\n    def test_bad(self): self.fail('stop')\n",
            )
            _write_synthetic_suite(
                suites_dir,
                "test_ff_2_pass.py",
                "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n",
            )

            proc = _run_runner(
                [
                    "--tests-dir",
                    str(suites_dir),
                    "--modules",
                    "test_ff_1_fail.py",
                    "test_ff_2_pass.py",
                    "--fail-fast",
                    "--output",
                    str(out_dir),
                ]
            )
            self.assertNotEqual(proc.returncode, 0)
            summary_path = out_dir / "summary.json"
            self.assertTrue(summary_path.is_file(), proc.stdout + proc.stderr)
            report = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertTrue(report["summary"]["fail_fast_triggered"])
            self.assertEqual(report["executed"], 1)
            self.assertEqual(report["not_run"], 1)
            self.assertTrue((out_dir / "test_ff_1_fail.log").is_file())


class TestM21DiscoveryAndWorkflow(unittest.TestCase):
    """Verify full/specialized suite discovery and GitHub Actions workflow integrity."""

    def _list_tier(self, tier: str) -> List[str]:
        proc = _run_runner(["--tier", tier, "--list"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()]

    def test_full_tier_covers_all_required_suites_and_excludes_legacy(self):
        full_suites = self._list_tier("full")
        full_set = set(full_suites)

        # Verify all on-disk suites matching specialized, controls, and M1-M21 patterns.
        disk_gallery = {p.name for p in TESTS_DIR.glob("test_gallery_*.py")}
        disk_drawingview = {p.name for p in TESTS_DIR.glob("test_drawingview_*.py")}
        disk_workbench = {p.name for p in TESTS_DIR.glob("test_workbench_*.py")}
        disk_material = {p.name for p in TESTS_DIR.glob("test_material_*.py")}
        disk_controls = {p.name for p in TESTS_DIR.glob("test_controls_*.py")}
        disk_milestones = {
            p.name
            for p in TESTS_DIR.glob("test_m*.py")
            if re.fullmatch(r"test_m(\d+)_.+\.py", p.name) and 1 <= int(re.fullmatch(r"test_m(\d+)_.+\.py", p.name).group(1)) <= 21
        }
        explicit_specialized = {
            "test_native_frame_theme.py",
            "test_p1_popup_material.py",
            "test_p2_data_and_pro_material.py",
            "test_window_material_acceptance.py",
        }

        all_specialized = disk_gallery | disk_drawingview | disk_workbench | disk_material | explicit_specialized
        self.assertGreaterEqual(len(all_specialized), 33)
        self.assertTrue(all_specialized.issubset(full_set), f"Missing specialized: {all_specialized - full_set}")
        self.assertTrue(disk_controls.issubset(full_set), f"Missing controls: {disk_controls - full_set}")
        self.assertTrue(disk_milestones.issubset(full_set), f"Missing milestones: {disk_milestones - full_set}")
        self.assertIn("test_m21_ci_runner.py", full_set)
        self.assertIn("test_fix_verification.py", full_set)

        # Legacy manual/GUI scripts must stay excluded.
        self.assertNotIn("test_auto_resize_demo.py", full_set)
        self.assertNotIn("test_detailed_mica.py", full_set)

        specialized_tier = set(self._list_tier("specialized"))
        self.assertGreaterEqual(len(specialized_tier), 33)
        self.assertEqual(specialized_tier, all_specialized)

    def test_workflow_yaml_parses_and_wires_all_tiers_and_triggers(self):
        self.assertTrue(WORKFLOW_FILE.is_file())
        data = _load_yaml(WORKFLOW_FILE)
        raw_text = WORKFLOW_FILE.read_text(encoding="utf-8")

        # Triggers: push/pull_request on PySide6 with required paths, plus schedule and workflow_dispatch.
        on_cfg = data.get("on", data.get(True))
        self.assertIsInstance(on_cfg, dict)
        for event in ("push", "pull_request"):
            self.assertIn(event, on_cfg)
            self.assertIn("PySide6", on_cfg[event]["branches"])
            paths = set(on_cfg[event]["paths"])
            for required in (
                "qfluentwidgets/**",
                "examples/liber_gallery/**",
                "tests/**",
                "scripts/**",
                "setup.py",
                "CHANGELOG.md",
                ".github/workflows/tests.yml",
            ):
                self.assertIn(required, paths, f"Missing {required} in {event}.paths")

        self.assertIn("schedule", on_cfg)
        self.assertTrue(isinstance(on_cfg["schedule"], list) and len(on_cfg["schedule"]) >= 1)
        self.assertIn("cron", on_cfg["schedule"][0])
        self.assertIn("workflow_dispatch", on_cfg)

        # Tiered jobs and key script wiring.
        jobs = data["jobs"]
        self.assertIsInstance(jobs, dict)
        self.assertIn("api-and-devtools", jobs)
        self.assertIn("fast-checks", jobs)
        self.assertIn("milestone-full", jobs)
        self.assertIn("windows-slim", jobs)

        self.assertIn("scripts/run_test_suites.py --tier fast", raw_text)
        self.assertIn("scripts/run_test_suites.py --tier full", raw_text)
        self.assertIn("scripts/run_test_suites.py --tier slim", raw_text)
        self.assertIn("scripts/verify_m18_stability.py", raw_text)
        self.assertIn("scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json", raw_text)
        self.assertIn("scripts/m17_devtools.py validate", raw_text)

        # Confirm full tier invoked by workflow covers all 33+ specialized modules.
        specialized_tier = self._list_tier("specialized")
        full_tier = set(self._list_tier("full"))
        self.assertGreaterEqual(len(specialized_tier), 33)
        self.assertTrue(set(specialized_tier).issubset(full_tier))

        # Verify Ubuntu full job runtime deps and step-scoped Xvfb/xcb isolation.
        full_job = jobs["milestone-full"]
        self.assertNotIn("QFW_OPENGL_QPA_PLATFORM", full_job.get("env", {}))
        self.assertNotIn("LIBGL_ALWAYS_SOFTWARE", full_job.get("env", {}))
        for other_name, other_job in jobs.items():
            if other_name == "milestone-full":
                continue
            self.assertNotIn("QFW_OPENGL_QPA_PLATFORM", other_job.get("env", {}))
            for step in other_job.get("steps", []):
                step_env = step.get("env") or {}
                self.assertNotIn("QFW_OPENGL_QPA_PLATFORM", step_env)
                self.assertNotIn("LIBGL_ALWAYS_SOFTWARE", step_env)

        full_steps = full_job["steps"]
        apt_step = next(s for s in full_steps if "Install Linux Qt headless libraries" in str(s.get("name", "")))
        apt_run = str(apt_step.get("run", ""))
        if apt_run:  # fallback YAML subset parser leaves block scalars blank
            for pkg in ("xvfb", "xauth", "libgl1-mesa-dri", "libva-drm2", "libva2", "libpulse0", "libx11-xcb1"):
                self.assertIn(pkg, apt_run)
        else:
            for pkg in ("xvfb", "xauth", "libgl1-mesa-dri", "libva-drm2", "libva2", "libpulse0", "libx11-xcb1"):
                self.assertIn(pkg, raw_text)

        win_step = next(s for s in full_steps if s.get("if") == "runner.os == 'Windows'" and "scripts/run_test_suites.py" in str(s.get("run", "")))
        self.assertNotIn("xvfb-run", str(win_step.get("run", "")))
        self.assertEqual((win_step.get("env") or {}).get("QFW_OPENGL_QPA_PLATFORM"), None)
        self.assertEqual((win_step.get("env") or {}).get("LIBGL_ALWAYS_SOFTWARE"), None)

        linux_step = next(s for s in full_steps if s.get("if") == "runner.os == 'Linux'" and "scripts/run_test_suites.py" in str(s.get("run", "")))
        linux_env = linux_step.get("env") or {}
        self.assertEqual(str(linux_env.get("LIBGL_ALWAYS_SOFTWARE")), "1")
        self.assertEqual(linux_env.get("QFW_OPENGL_QPA_PLATFORM"), "xcb")
        self.assertIn(
            "xvfb-run -a -s '-screen 0 1920x1080x24' python -B -X faulthandler scripts/run_test_suites.py --tier full --jobs 1 --timeout 240 --output test-reports/full",
            str(linux_step.get("run", "")),
        )


class TestM21OpenGLXcbEnvIsolation(unittest.TestCase):
    """Verify QFW_OPENGL_QPA_PLATFORM=xcb applies strictly to the 5 Linux full OpenGL suites."""

    def test_xcb_override_strictly_scoped(self):
        from unittest import mock

        from scripts import run_test_suites as runner

        target_suites = (
            "test_drawingview_data_review.py",
            "test_drawingview_interaction_fixes.py",
            "test_drawingview_round2.py",
            "test_drawingview_zones_and_blank.py",
            "test_p2_data_and_pro_material.py",
        )
        self.assertEqual(set(runner.OPENGL_XCB_SUITES), set(target_suites))

        # Enabled on Linux + full + explicit switch + one of the 5 OpenGL suites.
        base_env = {"QT_QPA_PLATFORM": "offscreen", "QFW_OPENGL_QPA_PLATFORM": "xcb"}
        with mock.patch.object(runner.sys, "platform", "linux"), mock.patch.dict(
            runner.os.environ, base_env, clear=True
        ):
            for name in target_suites:
                env = runner._build_env(REPO_ROOT, "full", suite_filename=name)
                self.assertEqual(env["QT_QPA_PLATFORM"], "xcb", name)

            # Other modules in full stay offscreen.
            for other in (
                "test_drawingview_gallery_integration.py",
                "test_gallery_official_targets.py",
                "test_native_frame_theme.py",
                "test_m21_ci_runner.py",
                None,
            ):
                env = runner._build_env(REPO_ROOT, "full", suite_filename=other)
                self.assertEqual(env["QT_QPA_PLATFORM"], "offscreen", repr(other))

            # Other tiers stay offscreen even for the 5 OpenGL suites.
            for tier in ("fast", "specialized", "slim"):
                for name in target_suites:
                    env = runner._build_env(REPO_ROOT, tier, suite_filename=name)
                    self.assertEqual(env["QT_QPA_PLATFORM"], "offscreen", f"{tier}:{name}")

        # Disabled / unset / wrong switch value stays offscreen even on Linux + full.
        for switch_val in ("", "offscreen", "wayland", "1"):
            test_env = {"QT_QPA_PLATFORM": "offscreen", "QFW_OPENGL_QPA_PLATFORM": switch_val}
            with mock.patch.object(runner.sys, "platform", "linux"), mock.patch.dict(
                runner.os.environ, test_env, clear=True
            ):
                for name in target_suites:
                    env = runner._build_env(REPO_ROOT, "full", suite_filename=name)
                    self.assertEqual(env["QT_QPA_PLATFORM"], "offscreen", f"{switch_val!r}:{name}")

        with mock.patch.object(runner.sys, "platform", "linux"), mock.patch.dict(
            runner.os.environ, {"QT_QPA_PLATFORM": "offscreen"}, clear=True
        ):
            for name in target_suites:
                env = runner._build_env(REPO_ROOT, "full", suite_filename=name)
                self.assertEqual(env["QT_QPA_PLATFORM"], "offscreen", name)

        # Non-Linux platforms never activate xcb override even with switch + full + target suite.
        for platform_name in ("win32", "darwin"):
            with mock.patch.object(runner.sys, "platform", platform_name), mock.patch.dict(
                runner.os.environ, base_env, clear=True
            ):
                for name in target_suites:
                    env = runner._build_env(REPO_ROOT, "full", suite_filename=name)
                    self.assertEqual(env["QT_QPA_PLATFORM"], "offscreen", f"{platform_name}:{name}")

        # Native tier preserves caller env without forcing offscreen.
        with mock.patch.object(runner.sys, "platform", "linux"), mock.patch.dict(
            runner.os.environ, {}, clear=True
        ):
            env = runner._build_env(REPO_ROOT, "native", suite_filename=target_suites[0])
            self.assertNotIn("QT_QPA_PLATFORM", env)


if __name__ == "__main__":
    unittest.main()
