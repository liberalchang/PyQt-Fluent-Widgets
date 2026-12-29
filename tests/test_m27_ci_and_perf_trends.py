# coding:utf-8
"""Deterministic tests for M27.4 classification gate, CI workflow triggers, and perf trends."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNNER_SCRIPT = REPO_ROOT / "scripts" / "run_test_suites.py"
BENCH_SCRIPT = REPO_ROOT / "scripts" / "benchmark_m27_trends.py"
TESTS_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "tests.yml"
PERF_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "performance.yml"
TESTS_DIR = REPO_ROOT / "tests"

for _p in (str(REPO_ROOT), str(REPO_ROOT / "scripts"), str(REPO_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import benchmark_m27_trends as m27_bench  # noqa: E402
import run_test_suites  # noqa: E402
from test_m21_ci_runner import _load_yaml  # noqa: E402


def _base_env() -> dict[str, str]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)
    return env


class TestM27ClassificationGate(unittest.TestCase):
    """Verify --check-classification passes on repo tests/ and catches unclassified files."""

    def test_real_tests_dir_is_clean(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(RUNNER_SCRIPT), "--check-classification"],
            cwd=str(REPO_ROOT),
            env=_base_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["unclassified"], [])
        self.assertEqual(report["missingEntries"], [])
        self.assertEqual(report["overlapEntries"], [])
        self.assertEqual(
            report["fullCount"] + report["excludedLegacyCount"],
            report["totalTestFiles"],
        )

        # Verify M26 native suites are registered.
        for name in (
            "test_m26_round_tab_bar.py",
            "test_m26_drop_import_layout.py",
            "test_m26_filter_batch_layout.py",
            "test_m26_a11y_audit.py",
        ):
            self.assertIn(name, run_test_suites.NATIVE_SUITES)

    def test_unclassified_stray_file_fails_with_exit_code_1(self):
        with tempfile.TemporaryDirectory(prefix="m27-cls-") as tmp:
            tmp_dir = Path(tmp)
            stray = tmp_dir / "test_stray_unclassified.py"
            stray.write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): pass\n",
                encoding="utf-8",
            )
            out_json = tmp_dir / "cls.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(RUNNER_SCRIPT),
                    "--check-classification",
                    "--tests-dir",
                    str(tmp_dir),
                    "--output",
                    str(out_json),
                ],
                cwd=str(REPO_ROOT),
                env=_base_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["ok"])
            self.assertIn("test_stray_unclassified.py", report["unclassified"])
            self.assertTrue(report["missingEntries"])
            self.assertIn("test_stray_unclassified.py", proc.stderr)
            self.assertTrue(out_json.is_file())


class TestM27WorkflowTriggers(unittest.TestCase):
    """Verify tests.yml and performance.yml structure, triggers, and M27 steps."""

    def test_tests_workflow_triggers_and_classification_gate(self):
        self.assertTrue(TESTS_WORKFLOW.is_file())
        data = _load_yaml(TESTS_WORKFLOW)
        on_cfg = data.get("on", data.get(True))
        self.assertIsInstance(on_cfg, dict)

        required_paths = (
            "examples/app_workflows/**",
            "examples/liber_gallery/**",
            "docs/设计文档/**",
            "docs/site/**",
            "qfluentwidgets/**",
            "tests/**",
            "scripts/**",
            "setup.py",
            "CHANGELOG.md",
            ".github/workflows/tests.yml",
        )
        for event in ("push", "pull_request"):
            paths = set(on_cfg[event]["paths"])
            for required in required_paths:
                self.assertIn(required, paths, f"Missing {required} in {event}.paths")

        api_job = data["jobs"]["api-and-devtools"]
        run_cmds = [str(step.get("run", "")) for step in api_job.get("steps", [])]
        self.assertTrue(
            any("scripts/run_test_suites.py --check-classification" in cmd for cmd in run_cmds),
            f"api-and-devtools missing --check-classification step: {run_cmds}",
        )

    def test_performance_workflow_runs_m11_and_m27_benchmarks(self):
        self.assertTrue(PERF_WORKFLOW.is_file())
        data = _load_yaml(PERF_WORKFLOW)
        raw_text = PERF_WORKFLOW.read_text(encoding="utf-8")

        self.assertEqual(data["permissions"]["contents"], "read")
        self.assertNotIn("\t", raw_text)
        self.assertIn("scripts/benchmark_gallery.py", raw_text)
        self.assertIn("scripts/benchmark_m27_trends.py", raw_text)
        self.assertIn("--tolerance-factor", raw_text)
        self.assertIn("--enforce-gates", raw_text)
        self.assertIn("benchmark-m27-trends.json", raw_text)
        self.assertIn("GITHUB_STEP_SUMMARY", raw_text)

        upload_steps = [
            step
            for step in data["jobs"]["benchmark"].get("steps", [])
            if str(step.get("uses", "")).startswith("actions/upload-artifact")
        ]
        uploaded_paths = {str(s.get("with", {}).get("path", "")) for s in upload_steps}
        self.assertIn("benchmark-report.json", uploaded_paths)
        self.assertIn("benchmark-m27-trends.json", uploaded_paths)


class TestM27PerfTrendBenchmark(unittest.TestCase):
    """Verify benchmark_m27_trends.py CLI output and baseline regression detection."""

    def test_baseline_comparison_detects_synthetic_regression(self):
        baseline = {
            "metrics": {
                "base_import_ms": 200.0,
                "first_button_ms": 100.0,
                "import_plus_first_button_ms": 300.0,
                "combo_1000_ms": 80.0,
                "multi_combo_1000_ms": 40.0,
                "search_100k_init_ms": 5.0,
            }
        }
        current = {
            "metrics": {
                "base_import_ms": 220.0,      # +20ms, ratio=1.10 -> ok
                "first_button_ms": 100.0,     # 0ms, ratio=1.00 -> ok
                "import_plus_first_button_ms": 320.0,  # ok
                "combo_1000_ms": 140.0,       # +60ms, ratio=1.75 -> regression at 1.25x
                "multi_combo_1000_ms": 42.0,  # ok
                "search_100k_init_ms": 10.0,  # +5ms, ratio=2.00 -> regression at 1.25x
            }
        }
        trend = m27_bench.compare_with_baseline(current, baseline, tolerance_factor=1.25)
        self.assertTrue(trend["has_regressions"])
        self.assertEqual(trend["regressions"], ["combo_1000_ms", "search_100k_init_ms"])
        self.assertAlmostEqual(trend["metrics"]["combo_1000_ms"]["delta_ms"], 60.0)
        self.assertAlmostEqual(trend["metrics"]["combo_1000_ms"]["ratio"], 1.75)
        self.assertTrue(trend["metrics"]["combo_1000_ms"]["regressed"])
        self.assertFalse(trend["metrics"]["base_import_ms"]["regressed"])
        self.assertAlmostEqual(trend["metrics"]["base_import_ms"]["delta_ms"], 20.0)
        self.assertAlmostEqual(trend["metrics"]["base_import_ms"]["ratio"], 1.1)

    def test_cli_runs_single_sample_and_writes_valid_json(self):
        with tempfile.TemporaryDirectory(prefix="m27-bench-") as tmp:
            out_path = Path(tmp) / "m27-trends.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(BENCH_SCRIPT),
                    "--samples",
                    "1",
                    "--tolerance-factor",
                    "2.5",
                    "--enforce-gates",
                    "--output",
                    str(out_path),
                ],
                cwd=str(REPO_ROOT),
                env=_base_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(out_path.is_file(), proc.stdout + proc.stderr)

            report = json.loads(out_path.read_text(encoding="utf-8"))
            for section in ("environment", "startup", "interactions", "metrics", "gates"):
                self.assertIn(section, report)

            loaded_deps = report["startup"]["loaded_optional_deps"]
            for dep in (
                "numpy",
                "PIL",
                "scipy",
                "colorthief",
                "vispy",
                "open3d",
                "PySide6.QtWebEngineWidgets",
            ):
                self.assertFalse(loaded_deps[dep], f"Unexpected optional dep loaded: {dep}")

            interactions = report["interactions"]
            self.assertEqual(interactions["combo_1000"]["intermediate_adjust_size_calls"], 0)
            self.assertLessEqual(interactions["combo_1000"]["max_adjust_size_calls"], 5)
            self.assertEqual(interactions["multi_combo_1000"]["intermediate_adjust_size_calls"], 0)
            self.assertLessEqual(interactions["multi_combo_1000"]["max_adjust_size_calls"], 3)
            self.assertLessEqual(interactions["search_100k"]["max_resident_pages"], 3)
            self.assertLessEqual(interactions["search_100k"]["max_resident_rows"], 300)
            self.assertEqual(interactions["cache_governance"]["active_scopes_after_clear"], 0)
            self.assertEqual(interactions["cache_governance"]["shrink_out_of_range_items"], 0)
            self.assertTrue(report["gates"]["ok"])


if __name__ == "__main__":
    unittest.main()
