# coding:utf-8
"""Structured isolated-subprocess unittest runner for PySide6-Fluent-Widgets-Liber.

Discovers and classifies all non-interactive regression suites under ``tests/test_*.py``
while explicitly excluding legacy manual/GUI demo scripts. Each suite runs in a fresh
isolated Python subprocess with ``-B -X faulthandler`` and emits a structured status:

- ``passed``: exit code 0, ran > 0 tests, skipped == 0, unittest reported ``OK``.
- ``passed_with_skips``: exit code 0, ran > 0 tests, skipped > 0 (records count & reasons).
- ``assertion_failure``: non-zero exit code with unittest ``FAILED`` / ``FAIL:`` / ``ERROR:`` summary.
- ``crash``: abnormal/native exit code (e.g. Windows ``0xC0000374``, negative signal,
  POSIX signal code >= 128), faulthandler fatal traceback, non-zero exit without unittest
  summary, or exit code 0 with 0 tests / missing ``OK``.
- ``timeout``: subprocess exceeded ``--timeout`` seconds.

Usage examples:
    python -B -X faulthandler scripts/run_test_suites.py --tier fast
    python -B -X faulthandler scripts/run_test_suites.py --tier specialized --jobs 2
    python -B -X faulthandler scripts/run_test_suites.py --tier full --output reports/full
    python -B -X faulthandler scripts/run_test_suites.py --tier full --list
    python -B -X faulthandler scripts/run_test_suites.py --modules test_m21_ci_runner.py test_fix_verification.py
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TESTS_DIR = REPO_ROOT / "tests"

TIERS = ("fast", "specialized", "full", "slim", "native")

# Specialized regression allowlist (33+ modules: gallery, drawingview, workbench,
# material, native_frame_theme, p1_popup_material, p2_data_and_pro_material,
# window_material_acceptance).
SPECIALIZED_PATTERN = re.compile(
    r"^test_(?:"
    r"gallery_.+|"
    r"drawingview_.+|"
    r"workbench_.+|"
    r"material_.+|"
    r"native_frame_theme|"
    r"p1_popup_material|"
    r"p2_data_and_pro_material|"
    r"window_material_acceptance"
    r")\.py$"
)

# Extended controls regression suites.
CONTROLS_PATTERN = re.compile(r"^test_controls_.+\.py$")

# Milestone regression suites (explicitly covers test_m1_* .. test_m21_* and future milestones).
MILESTONE_PATTERN = re.compile(r"^test_m(\d+)_.+\.py$")

# Standalone non-interactive verification suites converted to unittest.
STANDALONE_SUITES: Tuple[str, ...] = (
    "test_fix_verification.py",
)

# Explicitly documented legacy manual/GUI scripts excluded from automated CI discovery.
EXCLUDED_LEGACY_SCRIPTS: Tuple[str, ...] = (
    "test_auto_resize_demo.py",
    "test_chat_dialog.py",
    "test_color_pickers.py",
    "test_command_bar_advanced.py",
    "test_command_bar_orientation.py",
    "test_command_bar_views.py",
    "test_detailed_mica.py",
    "test_drag_only_splitter_complete.py",
    "test_drawing_view.py",
    "test_maximize_fix.py",
    "test_maximize_mica_effect.py",
    "test_menu_bar.py",
    "test_navigation.py",
    "test_navigation_acrylic.py",
    "test_navigation_layout_fix.py",
    "test_navigation_opengl.py",
    "test_navigation_titlebar_fix.py",
    "test_new_interaction.py",
    "test_presets_icons.py",
    "test_pywinstyles.py",
    "test_qml_splash.py",
    "test_simple_maximize.py",
    "test_sortable_table.py",
    "test_splitter.py",
    "test_streaming_chat.py",
    "test_tool_panel.py",
    "test_tool_panel_views.py",
    "test_tool_panel_with_text.py",
    "test_tooltip_follow.py",
    "test_tooltip_slider.py",
    "test_top_navigation.py",
    "test_top_navigation_simple.py",
    "test_top_navigation_window.py",
    "test_vispy_widget.py",
)

FAST_SUITES: Tuple[str, ...] = (
    "test_fix_verification.py",
    "test_m1_stability.py",
    "test_m2_design_tokens.py",
    "test_m10_release.py",
    "test_m12_public_api.py",
    "test_m17_dev.py",
    "test_m18_destroyed_signal_safety.py",
    "test_m21_catalog_map.py",
    "test_m21_ci_runner.py",
    "test_m21_hotspot_split.py",
    "test_m21_typing_api.py",
    "test_material_controller.py",
    "test_material_surface.py",
)

SLIM_SUITES: Tuple[str, ...] = (
    "test_m1_stability.py",
    "test_m10_release.py",
)

NATIVE_SUITES: Tuple[str, ...] = (
    "test_drawingview_gallery_integration.py",
    "test_drawingview_round2.py",
    "test_fix_verification.py",
    "test_gallery_dark_and_hybrid_fixes.py",
    "test_gallery_material_chrome.py",
    "test_gallery_theme_and_material_styles.py",
    "test_gallery_window_material_ui_polish.py",
    "test_m7_engineering_visualization.py",
    "test_m26_a11y_audit.py",
    "test_m26_drop_import_layout.py",
    "test_m26_filter_batch_layout.py",
    "test_m26_round_tab_bar.py",
    "test_material_controller.py",
    "test_material_surface.py",
    "test_native_frame_theme.py",
    "test_p1_popup_material.py",
    "test_p2_data_and_pro_material.py",
    "test_window_material_acceptance.py",
)

# Output parsing regexes.
_RAN_RE = re.compile(r"^Ran (\d+) tests? in ", re.MULTILINE)
_SKIPPED_COUNT_RE = re.compile(r"\bskipped=(\d+)\b")
_OK_RE = re.compile(r"^OK(?:\s|\(|$)", re.MULTILINE)
_FAILED_SUMMARY_RE = re.compile(r"^FAILED\s*\(", re.MULTILINE)
_FAIL_OR_ERROR_HEADER_RE = re.compile(r"^(?:FAIL|ERROR): ", re.MULTILINE)
_SKIP_LINE_RE = re.compile(r"\bskipped\s+(['\"])(.*?)\1\s*$", re.MULTILINE)

_FATAL_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"Fatal Python error:", re.IGNORECASE),
    re.compile(r"Windows fatal exception:", re.IGNORECASE),
    re.compile(r"Segmentation fault", re.IGNORECASE),
    re.compile(r"Access violation", re.IGNORECASE),
    re.compile(r"Current thread 0x[0-9a-fA-F]+", re.IGNORECASE),
    re.compile(r"Thread 0x[0-9a-fA-F]+ \(most recent call first\):", re.IGNORECASE),
)

_PASSING_STATUSES = frozenset({"passed", "passed_with_skips"})


def classify_suite(filename: str) -> str:
    """Return the suite category for a test filename."""
    name = Path(filename).name
    if SPECIALIZED_PATTERN.fullmatch(name):
        return "specialized"
    if CONTROLS_PATTERN.fullmatch(name):
        return "controls"
    m = MILESTONE_PATTERN.fullmatch(name)
    if m and int(m.group(1)) >= 1:
        return "milestone"
    if name in STANDALONE_SUITES:
        return "standalone"
    return "legacy_excluded"


def is_automated_suite(filename: str) -> bool:
    """Return True if filename matches the automated non-interactive regression allowlist."""
    return classify_suite(filename) != "legacy_excluded"


def audit_classification(tests_dir: Path = DEFAULT_TESTS_DIR) -> Dict[str, Any]:
    """Audit test file classification completeness, overlaps, and missing static entries."""
    resolved_dir = Path(tests_dir).resolve()
    disk_files = sorted(p.name for p in resolved_dir.glob("test_*.py") if p.is_file())
    disk_set = set(disk_files)

    full_files = sorted(name for name in disk_files if is_automated_suite(name))
    full_set = set(full_files)
    excluded_set = set(EXCLUDED_LEGACY_SCRIPTS)

    unclassified = sorted(disk_set - full_set - excluded_set)
    overlap_entries = sorted(full_set & excluded_set)

    missing_entries: List[str] = []
    for label, entries in (
        ("EXCLUDED_LEGACY_SCRIPTS", EXCLUDED_LEGACY_SCRIPTS),
        ("FAST_SUITES", FAST_SUITES),
        ("SLIM_SUITES", SLIM_SUITES),
        ("NATIVE_SUITES", NATIVE_SUITES),
        ("STANDALONE_SUITES", STANDALONE_SUITES),
    ):
        for name in sorted(dict.fromkeys(entries)):
            if name not in disk_set:
                missing_entries.append(f"{label}:{name}")

    ok = not unclassified and not missing_entries and not overlap_entries
    return {
        "ok": ok,
        "testsDir": str(resolved_dir),
        "totalTestFiles": len(disk_files),
        "fullCount": len(full_files),
        "excludedLegacyCount": len(disk_set & excluded_set),
        "unclassified": unclassified,
        "missingEntries": missing_entries,
        "overlapEntries": overlap_entries,
    }


def _format_classification_remediation(report: Dict[str, Any]) -> str:
    """Build actionable remediation advice for classification audit failures."""
    lines = ["Test suite classification audit FAILED:"]
    if report["unclassified"]:
        lines.append(
            f"  - Unclassified ({len(report['unclassified'])}): {', '.join(report['unclassified'])}"
        )
        lines.append(
            "    Action: Rename to match SPECIALIZED_PATTERN / CONTROLS_PATTERN / MILESTONE_PATTERN, "
            "or register in STANDALONE_SUITES (automated) or EXCLUDED_LEGACY_SCRIPTS (manual demo)."
        )
    if report["overlapEntries"]:
        lines.append(
            f"  - Overlap between full and EXCLUDED_LEGACY_SCRIPTS ({len(report['overlapEntries'])}): "
            f"{', '.join(report['overlapEntries'])}"
        )
        lines.append(
            "    Action: Remove automated suites from EXCLUDED_LEGACY_SCRIPTS so each file belongs to exactly one category."
        )
    if report["missingEntries"]:
        lines.append(
            f"  - Missing/dead entries ({len(report['missingEntries'])}): {', '.join(report['missingEntries'])}"
        )
        lines.append(
            "    Action: Remove stale filenames or restore the missing test files in tests/."
        )
    return "\n".join(lines)


def _normalize_module_spec(spec: str, tests_dir: Path) -> Tuple[Path, str]:
    """Resolve an explicit --modules entry into (search_dir, filename)."""
    raw = spec.strip()
    p = Path(raw)
    if p.is_file():
        return p.resolve().parent, p.name

    candidate = raw
    if not candidate.endswith(".py"):
        if "/" in candidate or "\\" in candidate:
            p2 = Path(candidate + ".py")
            if p2.is_file():
                return p2.resolve().parent, p2.name
        elif "." in candidate:
            # Handle dotted module names such as tests.test_m1_stability
            parts = candidate.split(".")
            rel_path = REPO_ROOT.joinpath(*parts).with_suffix(".py")
            if rel_path.is_file():
                return rel_path.resolve().parent, rel_path.name
            candidate = parts[-1] + ".py"
        else:
            candidate = candidate + ".py"

    in_tests = tests_dir / candidate
    if in_tests.is_file():
        return tests_dir.resolve(), in_tests.name

    raise FileNotFoundError(f"Test module not found: {spec} (searched {tests_dir})")


def discover_suites(
    tests_dir: Path = DEFAULT_TESTS_DIR,
    tier: str = "full",
    modules: Optional[Sequence[str]] = None,
) -> List[str]:
    """Discover sorted suite filenames for a tier (or explicit module list)."""
    tests_dir = Path(tests_dir).resolve()
    if modules:
        # Preserve caller order while deduplicating.
        seen = set()
        result: List[str] = []
        for spec in modules:
            _, name = _normalize_module_spec(spec, tests_dir)
            if spec not in seen:
                seen.add(spec)
                result.append(spec)
        return result

    if tier not in TIERS:
        raise ValueError(f"Unknown tier: {tier!r}. Expected one of: {', '.join(TIERS)}")

    all_files = sorted(p.name for p in tests_dir.glob("test_*.py") if p.is_file())
    if tier == "full":
        return [name for name in all_files if is_automated_suite(name)]
    if tier == "specialized":
        return [name for name in all_files if SPECIALIZED_PATTERN.fullmatch(name)]
    if tier == "fast":
        return [name for name in FAST_SUITES if (tests_dir / name).is_file()]
    if tier == "slim":
        return [name for name in SLIM_SUITES if (tests_dir / name).is_file()]
    if tier == "native":
        return [name for name in NATIVE_SUITES if (tests_dir / name).is_file()]
    return []


def _is_abnormal_exit_code(exit_code: int) -> bool:
    """Return True for native crash / signal exit codes on Windows or POSIX."""
    if exit_code < 0:
        return True
    # Windows NTSTATUS/HRESULT exception codes (e.g. 0xC0000374 = 3221226356,
    # 0xC0000005 = 3221225477, 0x80000003 = 2147483651).
    if exit_code >= 0x80000000:
        return True
    # POSIX signal-encoded exit codes (e.g. 134 SIGABRT, 139 SIGSEGV).
    if 128 <= exit_code <= 255:
        return True
    return False


def _has_fatal_output(text: str) -> bool:
    """Return True if output contains faulthandler or native fatal crash signatures."""
    return any(pattern.search(text) for pattern in _FATAL_PATTERNS)


def parse_skip_reasons(text: str) -> List[str]:
    """Extract unique skip reasons reported by unittest -v output."""
    reasons: List[str] = []
    seen = set()
    for match in _SKIP_LINE_RE.finditer(text):
        reason = match.group(2).strip()
        if reason and reason not in seen:
            seen.add(reason)
            reasons.append(reason)
    return reasons


def classify_result(
    exit_code: Optional[int],
    output_text: str,
    *,
    timed_out: bool = False,
    timeout_seconds: Optional[float] = None,
) -> Dict[str, Any]:
    """Classify a single isolated unittest subprocess execution into 5 statuses."""
    ran_match = _RAN_RE.search(output_text)
    count = int(ran_match.group(1)) if ran_match else 0
    skipped_match = _SKIPPED_COUNT_RE.search(output_text)
    skipped = int(skipped_match.group(1)) if skipped_match else 0
    skip_reasons = parse_skip_reasons(output_text) if skipped > 0 or _SKIP_LINE_RE.search(output_text) else []
    has_ok = bool(_OK_RE.search(output_text))
    has_unittest_failure = bool(
        _FAILED_SUMMARY_RE.search(output_text) or _FAIL_OR_ERROR_HEADER_RE.search(output_text)
    )
    has_fatal = _has_fatal_output(output_text)

    if timed_out:
        detail = f"timeout_after_{timeout_seconds}s" if timeout_seconds is not None else "timeout"
        return {
            "status": "timeout",
            "exit_code": None,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": detail,
        }

    if exit_code is None:
        return {
            "status": "crash",
            "exit_code": None,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": "missing_exit_code",
        }

    if has_fatal:
        return {
            "status": "crash",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": "fatal_traceback",
        }

    if _is_abnormal_exit_code(exit_code):
        return {
            "status": "crash",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": f"abnormal_exit_code_0x{exit_code & 0xFFFFFFFF:08X}" if exit_code >= 0 else f"signal_{exit_code}",
        }

    if exit_code != 0:
        if has_unittest_failure and ran_match is not None:
            return {
                "status": "assertion_failure",
                "exit_code": exit_code,
                "count": count,
                "skipped": skipped,
                "skip_reasons": skip_reasons,
                "detail": "unittest_failure",
            }
        return {
            "status": "crash",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": "nonzero_without_unittest_summary",
        }

    # exit_code == 0
    if count <= 0:
        return {
            "status": "crash",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": "no_tests_run",
        }

    if not has_ok:
        return {
            "status": "crash",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": "missing_ok_summary",
        }

    if skipped > 0:
        return {
            "status": "passed_with_skips",
            "exit_code": exit_code,
            "count": count,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
            "detail": f"skipped_{skipped}",
        }

    return {
        "status": "passed",
        "exit_code": exit_code,
        "count": count,
        "skipped": 0,
        "skip_reasons": [],
        "detail": "",
    }


def _resolve_output_targets(output_arg: Optional[Path]) -> Tuple[Optional[Path], Optional[Path]]:
    """Return (json_path, log_dir) for --output <json-or-dir>."""
    if output_arg is None:
        return None, None
    resolved = output_arg.resolve()
    if resolved.suffix.lower() == ".json":
        resolved.parent.mkdir(parents=True, exist_ok=True)
        return resolved, None
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved / "summary.json", resolved


OPENGL_QPA_ENV_VAR = "QFW_OPENGL_QPA_PLATFORM"
OPENGL_XCB_SUITES = frozenset({
    "test_drawingview_data_review.py",
    "test_drawingview_interaction_fixes.py",
    "test_drawingview_round2.py",
    "test_drawingview_zones_and_blank.py",
    "test_p2_data_and_pro_material.py",
})


def _build_env(
    repo_root: Path,
    tier: str,
    suite_filename: Optional[str] = None,
) -> Dict[str, str]:
    """Build subprocess environment variables for a test suite execution."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    repo_str = str(repo_root)
    if existing_pp:
        parts = existing_pp.split(os.pathsep)
        if repo_str not in parts:
            env["PYTHONPATH"] = os.pathsep.join([repo_str, existing_pp])
    else:
        env["PYTHONPATH"] = repo_str
    opengl_qpa = env.get(OPENGL_QPA_ENV_VAR, "").strip()
    if (
        sys.platform.startswith("linux")
        and opengl_qpa == "xcb"
        and tier == "full"
        and suite_filename in OPENGL_XCB_SUITES
    ):
        env["QT_QPA_PLATFORM"] = "xcb"
    elif tier != "native":
        env.setdefault("QT_QPA_PLATFORM", "offscreen")
    return env


def _format_suite_line(result: Dict[str, Any]) -> str:
    """Format a concise single-line summary for one suite result."""
    parts = [
        f"[{result['status']}] {result['suite']}",
        f"(ran={result['count']}, skipped={result['skipped']}, rc={result['exit_code']}, {result['duration_seconds']:.2f}s)",
    ]
    if result.get("detail"):
        parts.append(f"detail={result['detail']}")
    if result.get("skip_reasons"):
        parts.append(f"reasons={result['skip_reasons']}")
    return " ".join(parts)


def run_single_suite(
    suite_spec: str,
    *,
    tests_dir: Path,
    repo_root: Path,
    tier: str,
    timeout: float,
    log_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run one test suite in a fresh isolated subprocess and return structured metadata."""
    search_dir, filename = _normalize_module_spec(suite_spec, tests_dir)
    category = classify_suite(filename)
    env = _build_env(repo_root, tier, suite_filename=filename)

    cmd = [
        sys.executable,
        "-B",
        "-X",
        "faulthandler",
        "-m",
        "unittest",
        "discover",
        "-s",
        str(search_dir),
        "-p",
        filename,
        "-v",
    ]

    started = time.monotonic()
    timed_out = False
    exit_code: Optional[int] = None
    log_path: Optional[Path] = None

    if log_dir is not None:
        log_path = log_dir / f"{Path(filename).stem}.log"
        stream_ctx = log_path.open("wb")
    else:
        stream_ctx = tempfile.TemporaryFile()

    with stream_ctx as stream:
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(repo_root),
                env=env,
                timeout=timeout,
                check=False,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = None

        stream.flush()
        if log_path is None:
            stream.seek(0)
            raw_output = stream.read()
        else:
            raw_output = log_path.read_bytes()

    duration = time.monotonic() - started
    output_text = raw_output.decode("utf-8", errors="replace")
    classified = classify_result(
        exit_code,
        output_text,
        timed_out=timed_out,
        timeout_seconds=timeout,
    )

    result: Dict[str, Any] = {
        "suite": filename,
        "category": category,
        "status": classified["status"],
        "exit_code": classified["exit_code"],
        "count": classified["count"],
        "skipped": classified["skipped"],
        "skip_reasons": classified["skip_reasons"],
        "detail": classified["detail"],
        "duration_seconds": round(duration, 3),
        "log": log_path.name if log_path is not None else None,
    }
    if result["status"] not in _PASSING_STATUSES and output_text:
        tail = output_text.strip().splitlines()[-15:]
        result["output_tail"] = "\n".join(tail)
    return result


def build_report(
    *,
    tier: str,
    requested_total: int,
    results: List[Dict[str, Any]],
    duration_seconds: float,
    fail_fast_triggered: bool,
) -> Dict[str, Any]:
    """Assemble final JSON-serializable breakdown report."""
    counts = {
        "passed": 0,
        "passed_with_skips": 0,
        "assertion_failure": 0,
        "crash": 0,
        "timeout": 0,
    }
    total_tests = 0
    total_skipped = 0
    for item in results:
        status = item["status"]
        if status in counts:
            counts[status] += 1
        total_tests += int(item.get("count", 0))
        total_skipped += int(item.get("skipped", 0))

    not_run = max(0, requested_total - len(results))
    all_ok = (
        requested_total > 0
        and len(results) == requested_total
        and counts["assertion_failure"] == 0
        and counts["crash"] == 0
        and counts["timeout"] == 0
    )

    return {
        "tier": tier,
        "total": requested_total,
        "executed": len(results),
        "not_run": not_run,
        "duration_seconds": round(duration_seconds, 3),
        "summary": {
            **counts,
            "total_tests": total_tests,
            "total_skipped": total_skipped,
            "fail_fast_triggered": fail_fast_triggered,
            "ok": all_ok,
        },
        "suites": results,
    }


def _print_summary(report: Dict[str, Any]) -> None:
    s = report["summary"]
    print(
        "\nSummary: "
        f"executed={report['executed']}/{report['total']} "
        f"passed={s['passed']} "
        f"passed_with_skips={s['passed_with_skips']} (skipped_cases={s['total_skipped']}) "
        f"assertion_failure={s['assertion_failure']} "
        f"crash={s['crash']} "
        f"timeout={s['timeout']} "
        f"not_run={report['not_run']} "
        f"duration={report['duration_seconds']:.2f}s",
        flush=True,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tier",
        choices=TIERS,
        default="full",
        help="Suite tier to run (ignored when --modules is passed).",
    )
    parser.add_argument(
        "--modules",
        nargs="+",
        help="Explicit test module files or names to run instead of --tier discovery.",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="Number of concurrent isolated subprocesses (default: 1).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=240.0,
        help="Per-suite timeout in seconds (default: 240).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output JSON file path (*.json) or directory for logs + summary.json.",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop launching remaining suites after the first failure, crash, or timeout.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List matched suites and exit without executing tests.",
    )
    parser.add_argument(
        "--check-classification",
        action="store_true",
        help="Audit test file classification completeness, overlaps, and missing entries, then exit.",
    )
    parser.add_argument(
        "--tests-dir",
        type=Path,
        default=DEFAULT_TESTS_DIR,
        help="Directory containing test_*.py files (default: repo tests/).",
    )
    args = parser.parse_args(argv)

    if args.jobs < 1:
        parser.error("--jobs must be >= 1")
    if args.timeout <= 0:
        parser.error("--timeout must be > 0")

    tests_dir = args.tests_dir.resolve()
    if args.check_classification:
        audit_report = audit_classification(tests_dir=tests_dir)
        payload = json.dumps(audit_report, indent=2, ensure_ascii=False) + "\n"
        print(payload, end="", flush=True)
        if args.output is not None:
            out_path = args.output.resolve()
            if out_path.suffix.lower() == ".json":
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(payload, encoding="utf-8")
            else:
                out_path.mkdir(parents=True, exist_ok=True)
                (out_path / "classification.json").write_text(payload, encoding="utf-8")
        if not audit_report["ok"]:
            print(_format_classification_remediation(audit_report), file=sys.stderr, flush=True)
        return 0 if audit_report["ok"] else 1

    try:
        suites = discover_suites(tests_dir=tests_dir, tier=args.tier, modules=args.modules)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if not suites:
        print(f"Error: no suites matched for tier={args.tier}", file=sys.stderr)
        return 2

    effective_tier = "modules" if args.modules else args.tier
    json_path, log_dir = _resolve_output_targets(args.output)

    if args.list:
        for spec in suites:
            _, name = _normalize_module_spec(spec, tests_dir)
            print(name)
        if json_path is not None:
            payload = {
                "tier": effective_tier,
                "total": len(suites),
                "suites": [
                    {
                        "suite": _normalize_module_spec(spec, tests_dir)[1],
                        "category": classify_suite(_normalize_module_spec(spec, tests_dir)[1]),
                    }
                    for spec in suites
                ],
                "excluded_legacy_scripts": list(EXCLUDED_LEGACY_SCRIPTS),
            }
            json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0

    started = time.monotonic()
    results: List[Dict[str, Any]] = []
    fail_fast_triggered = False

    if args.jobs == 1:
        for spec in suites:
            item = run_single_suite(
                spec,
                tests_dir=tests_dir,
                repo_root=REPO_ROOT,
                tier=effective_tier,
                timeout=args.timeout,
                log_dir=log_dir,
            )
            results.append(item)
            print(_format_suite_line(item), flush=True)
            if item["status"] not in _PASSING_STATUSES and item.get("output_tail"):
                print(item["output_tail"], flush=True)
            if args.fail_fast and item["status"] not in _PASSING_STATUSES:
                fail_fast_triggered = True
                break
    else:
        stop_event = threading.Event()

        def _worker(spec: str) -> Optional[Dict[str, Any]]:
            if stop_event.is_set():
                return None
            item = run_single_suite(
                spec,
                tests_dir=tests_dir,
                repo_root=REPO_ROOT,
                tier=effective_tier,
                timeout=args.timeout,
                log_dir=log_dir,
            )
            if args.fail_fast and item["status"] not in _PASSING_STATUSES:
                stop_event.set()
            return item

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for item in pool.map(_worker, suites):
                if item is None:
                    fail_fast_triggered = True
                    continue
                results.append(item)
                print(_format_suite_line(item), flush=True)
                if item["status"] not in _PASSING_STATUSES and item.get("output_tail"):
                    print(item["output_tail"], flush=True)
        if args.fail_fast and stop_event.is_set():
            fail_fast_triggered = True

    total_duration = time.monotonic() - started
    report = build_report(
        tier=effective_tier,
        requested_total=len(suites),
        results=results,
        duration_seconds=total_duration,
        fail_fast_triggered=fail_fast_triggered,
    )
    _print_summary(report)

    if json_path is not None:
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Report written: {json_path}", flush=True)

    return 0 if report["summary"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
