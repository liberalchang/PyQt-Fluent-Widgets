# coding:utf-8
"""M27 performance trend, startup, and high-frequency interaction benchmark.

Measures:
1. Fresh-subprocess base import, first PushButton creation & paint, working set,
   qfluentwidgets module count, and strict optional dependency isolation.
2. High-frequency interaction timing and deterministic algorithmic invariants:
   - ComboBox 1,000-item popup open + MenuActionListWidget.adjustSize call count (0 intermediate, <= 5 total per M25).
   - MultiSelectionComboBox 1,000-item popup open + adjustSize call count (0 intermediate, <= 3 total).
   - 100k async filtered search (init, end-to-end, heartbeat stall, cache bounds).
   - AsyncPagedWindowCache governance after 200 completed pages + shrink + clear().
3. Optional baseline trend comparison (--baseline <prev.json>) computing delta_ms/ratio.
4. Hard invariant + tolerance-scaled gate evaluation (--enforce-gates).

Usage:
    python -B scripts/benchmark_m27_trends.py --samples 3 --tolerance-factor 1.25
    python -B scripts/benchmark_m27_trends.py --samples 5 --baseline prev.json --output out.json --enforce-gates
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]

OPTIONAL_DEPS: tuple[str, ...] = (
    "numpy",
    "PIL",
    "scipy",
    "colorthief",
    "vispy",
    "open3d",
    "PySide6.QtWebEngineWidgets",
)

TIMING_TARGETS_MS: Dict[str, float] = {
    "base_import_ms": 500.0,
    "import_plus_first_button_ms": 700.0,
    "combo_1000_ms": 300.0,
    "multi_combo_1000_ms": 120.0,
    "search_100k_init_ms": 30.0,
}

WS_AFTER_IMPORT_LIMIT_MIB = 80.0
# Existing M25 contract on ComboBox/MultiSelectionComboBox popup opens:
# 0 intermediate adjustSize calls (0 < count < N), and bounded total calls
# (ComboBox: 1 empty init + 4 at N=1000 == 5; MultiSelectionComboBox: 1 empty init + 2 at N=1000 == 3).
MAX_COMBO_ADJUST_SIZE_CALLS = 5
MAX_MULTI_COMBO_ADJUST_SIZE_CALLS = 3
MAX_INTERMEDIATE_ADJUST_SIZE_CALLS = 0
MAX_RESIDENT_PAGES = 3
MAX_RESIDENT_ROWS = 300
DEFAULT_SEARCH_QUERIES: tuple[str, ...] = (
    "asset",
    "asset_01234",
    "no_match_999999",
    "folder",
    "asset_999",
)


def _process_working_set_bytes() -> Optional[int]:
    """Return current process working set in bytes on Windows, else None."""
    if sys.platform != "win32":
        return None
    try:
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.wintypes.DWORD),
                ("PageFaultCount", ctypes.wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
        kernel32.K32GetProcessMemoryInfo.argtypes = [
            ctypes.wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            ctypes.wintypes.DWORD,
        ]
        kernel32.K32GetProcessMemoryInfo.restype = ctypes.wintypes.BOOL
        handle = kernel32.GetCurrentProcess()
        if kernel32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return int(counters.WorkingSetSize)
    except Exception:
        return None
    return None


def _mib(num_bytes: Optional[int]) -> Optional[float]:
    if num_bytes is None:
        return None
    return round(num_bytes / (1024.0 * 1024.0), 2)


def _summarize(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return {"count": 0, "median": None, "min": None, "max": None, "samples": []}
    return {
        "count": len(clean),
        "median": round(statistics.median(clean), 3),
        "min": round(min(clean), 3),
        "max": round(max(clean), 3),
        "samples": [round(v, 3) for v in clean],
    }


def _extract_comparable_metrics(report_or_metrics: Dict[str, Any]) -> Dict[str, float]:
    """Normalize a report dict (full JSON or flat metrics dict) into float metrics."""
    if "metrics" in report_or_metrics and isinstance(report_or_metrics["metrics"], dict):
        src = report_or_metrics["metrics"]
    else:
        src = report_or_metrics

    result: Dict[str, float] = {}
    for key in (
        "base_import_ms",
        "first_button_ms",
        "import_plus_first_button_ms",
        "ws_after_import_mib",
        "combo_1000_ms",
        "multi_combo_1000_ms",
        "search_100k_init_ms",
        "search_100k_e2e_ms",
        "search_100k_max_stall_ms",
    ):
        val = src.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            result[key] = float(val)
        elif isinstance(val, dict) and isinstance(val.get("median"), (int, float)):
            result[key] = float(val["median"])

    # Also support nested sections from a full benchmark_m27_trends.json report.
    startup = report_or_metrics.get("startup")
    if isinstance(startup, dict):
        for k in ("base_import_ms", "first_button_ms", "import_plus_first_button_ms", "ws_after_import_mib"):
            if k not in result and isinstance(startup.get(k), dict):
                med = startup[k].get("median")
                if isinstance(med, (int, float)):
                    result[k] = float(med)
            elif k not in result and isinstance(startup.get(k), (int, float)):
                result[k] = float(startup[k])

    interactions = report_or_metrics.get("interactions")
    if isinstance(interactions, dict):
        combo = interactions.get("combo_1000")
        if isinstance(combo, dict) and "combo_1000_ms" not in result:
            med = combo.get("open_median_ms")
            if isinstance(med, (int, float)):
                result["combo_1000_ms"] = float(med)
        multi = interactions.get("multi_combo_1000")
        if isinstance(multi, dict) and "multi_combo_1000_ms" not in result:
            med = multi.get("open_median_ms")
            if isinstance(med, (int, float)):
                result["multi_combo_1000_ms"] = float(med)
        search = interactions.get("search_100k")
        if isinstance(search, dict):
            mapping = (
                ("search_100k_init_ms", "main_thread_init_median_ms"),
                ("search_100k_e2e_ms", "end_to_end_median_ms"),
                ("search_100k_max_stall_ms", "max_event_loop_stall_ms"),
            )
            for out_k, in_k in mapping:
                if out_k not in result and isinstance(search.get(in_k), (int, float)):
                    result[out_k] = float(search[in_k])

    return result


def compare_with_baseline(
    current_report: Dict[str, Any],
    baseline_report: Dict[str, Any],
    *,
    tolerance_factor: float = 1.25,
) -> Dict[str, Any]:
    """Compute deltas and ratios against a prior baseline JSON report."""
    cur_metrics = _extract_comparable_metrics(current_report)
    base_metrics = _extract_comparable_metrics(baseline_report)

    comparisons: Dict[str, Dict[str, Any]] = {}
    regressions: List[str] = []

    for key in sorted(set(cur_metrics.keys()) & set(base_metrics.keys())):
        cur_val = cur_metrics[key]
        base_val = base_metrics[key]
        delta = round(cur_val - base_val, 3)
        ratio = round(cur_val / base_val, 3) if base_val > 0 else None
        is_regression = bool(base_val > 0 and cur_val > base_val * tolerance_factor)
        if is_regression:
            regressions.append(key)
        entry: Dict[str, Any] = {
            "baseline": round(base_val, 3),
            "current": round(cur_val, 3),
            "delta": delta,
            "ratio": ratio,
            "regressed": is_regression,
        }
        if key.endswith("_ms"):
            entry["delta_ms"] = delta
        comparisons[key] = entry

    return {
        "tolerance_factor": float(tolerance_factor),
        "metrics": comparisons,
        "regressions": regressions,
        "has_regressions": bool(regressions),
    }


def _startup_worker(repo_root: str) -> int:
    """Measure base import + first PushButton in a completely fresh Python subprocess."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    t0 = time.perf_counter()
    import qfluentwidgets  # noqa: F401
    t1 = time.perf_counter()
    base_import_ms = (t1 - t0) * 1000.0
    ws_after_import_mib = _mib(_process_working_set_bytes())

    loaded_optional_deps = {dep: (dep in sys.modules) for dep in OPTIONAL_DEPS}
    qfw_module_count = sum(
        1 for name in sys.modules if name == "qfluentwidgets" or name.startswith("qfluentwidgets.")
    )

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    tb0 = time.perf_counter()
    btn = qfluentwidgets.PushButton("M27 Bench")
    btn.resize(120, 36)
    btn.show()
    app.processEvents()
    _ = btn.grab()
    tb1 = time.perf_counter()
    first_button_ms = (tb1 - tb0) * 1000.0
    btn.close()
    btn.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()

    payload = {
        "base_import_ms": round(base_import_ms, 3),
        "first_button_ms": round(first_button_ms, 3),
        "import_plus_first_button_ms": round(base_import_ms + first_button_ms, 3),
        "ws_after_import_mib": ws_after_import_mib,
        "qfw_module_count": int(qfw_module_count),
        "loaded_optional_deps": loaded_optional_deps,
    }
    print(json.dumps(payload), flush=True)
    return 0


def measure_startup(samples: int) -> Dict[str, Any]:
    """Run fresh-subprocess startup measurements."""
    raw_samples: List[Dict[str, Any]] = []
    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)

    script_path = str(Path(__file__).resolve())
    for _ in range(samples):
        proc = subprocess.run(
            [sys.executable, "-B", script_path, "--_startup-worker", str(REPO_ROOT)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"Startup worker failed (rc={proc.returncode}): {proc.stderr or proc.stdout}"
            )
        lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        if not lines:
            raise RuntimeError(f"Startup worker emitted no JSON output: {proc.stderr}")
        raw_samples.append(json.loads(lines[-1]))

    any_loaded = {
        dep: any(bool(s["loaded_optional_deps"].get(dep)) for s in raw_samples)
        for dep in OPTIONAL_DEPS
    }

    return {
        "samples": len(raw_samples),
        "base_import_ms": _summarize([s["base_import_ms"] for s in raw_samples]),
        "first_button_ms": _summarize([s["first_button_ms"] for s in raw_samples]),
        "import_plus_first_button_ms": _summarize(
            [s["import_plus_first_button_ms"] for s in raw_samples]
        ),
        "ws_after_import_mib": _summarize([s["ws_after_import_mib"] for s in raw_samples]),
        "qfw_module_count": int(round(statistics.median(s["qfw_module_count"] for s in raw_samples))),
        "loaded_optional_deps": any_loaded,
    }


def _flush_qt(app, qcore_app_cls, qevent_cls) -> None:
    qcore_app_cls.sendPostedEvents(None, qevent_cls.Type.DeferredDelete)
    app.processEvents()
    qcore_app_cls.sendPostedEvents(None, qevent_cls.Type.DeferredDelete)
    app.processEvents()


def _measure_popup_interaction(
    *,
    app,
    qcore_app_cls,
    qevent_cls,
    menu_list_cls,
    make_combo,
    open_fn,
    close_fn,
    count_fn,
    size: int = 1000,
    samples: int = 3,
) -> Dict[str, Any]:
    """Measure popup open latency (uninstrumented) and adjustSize call counts (separate pass)."""
    def run_once(n: int, count_adjust: bool = False) -> tuple[float, List[int]]:
        combo = make_combo()
        combo.addItems(map(str, range(n)))
        combo.setMaxVisibleItems(8)
        combo.show()
        _flush_qt(app, qcore_app_cls, qevent_cls)

        adjust_item_counts: List[int] = []
        orig_adjust = menu_list_cls.adjustSize

        def _counting_adjust(view_self, *args, **kwargs):
            adjust_item_counts.append(int(view_self.count()))
            return orig_adjust(view_self, *args, **kwargs)

        try:
            if count_adjust:
                with patch.object(menu_list_cls, "adjustSize", _counting_adjust):
                    t0 = time.perf_counter()
                    open_fn(combo)
                    app.processEvents()
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
            else:
                t0 = time.perf_counter()
                open_fn(combo)
                app.processEvents()
                elapsed_ms = (time.perf_counter() - t0) * 1000.0

            got_count = count_fn(combo)
            if got_count != n:
                raise AssertionError(f"Expected {n} popup items, got {got_count}")
        finally:
            close_fn(combo)
            combo.close()
            combo.deleteLater()
            _flush_qt(app, qcore_app_cls, qevent_cls)

        return elapsed_ms, adjust_item_counts

    # Warm-up
    run_once(10, count_adjust=False)

    # Clean uninstrumented timing samples
    timings: List[float] = []
    for _ in range(samples):
        ms, _ = run_once(size, count_adjust=False)
        timings.append(ms)

    # Separate deterministic algorithm call-count audit
    _, item_counts = run_once(size, count_adjust=True)
    intermediate_calls = sum(1 for c in item_counts if 0 < c < size)
    full_item_calls = sum(1 for c in item_counts if c == size)

    summary = _summarize(timings)
    return {
        "item_count": size,
        "open_median_ms": summary["median"],
        "open_min_ms": summary["min"],
        "open_max_ms": summary["max"],
        "open_samples_ms": summary["samples"],
        "adjust_size_calls": [len(item_counts)],
        "adjust_size_item_counts": item_counts,
        "max_adjust_size_calls": len(item_counts),
        "full_item_adjust_size_calls": full_item_calls,
        "intermediate_adjust_size_calls": intermediate_calls,
    }


def _measure_cache_governance(app, qcore_app_cls, qevent_cls) -> Dict[str, Any]:
    """Verify AsyncPagedWindowCache scope reclamation and shrink clipping invariants."""
    from qfluentwidgets.components.data_workspace import AsyncPagedWindowCache

    cache = AsyncPagedWindowCache(totalCount=25_000, pageSize=100, maxCachedPages=3)
    guard = cache.guard()
    try:
        for page_idx in range(200):
            tok = cache.beginPageFetch(page_idx)
            if tok is None:
                raise AssertionError(f"beginPageFetch({page_idx}) returned None")
            rows = [{"id": page_idx * 100 + i} for i in range(100)]
            if not cache.completePageFetch(page_idx, tok, rows):
                raise AssertionError(f"completePageFetch({page_idx}) returned False")

        active_scopes_after_200 = int(guard.stats()["activeScopes"])
        resident_pages_after_200 = int(cache.residentPages())
        resident_rows_after_200 = int(cache.residentItems())

        # Shrink total count to 50 without clearCache -> cached page 199 must be clipped/evicted.
        cache.setTotalCount(50, clearCache=False)
        shrink_out_of_range = 0
        for p in range(1, 200):
            if cache.peekPage(p) is not None:
                shrink_out_of_range += 1
        if cache.peekItem(50) is not None:
            shrink_out_of_range += 1
        resident_pages_after_shrink = int(cache.residentPages())
        resident_rows_after_shrink = int(cache.residentItems())

        cache.clear()
        active_scopes_after_clear = int(guard.stats()["activeScopes"])
        return {
            "completed_pages": 200,
            "active_scopes_after_200": active_scopes_after_200,
            "resident_pages_after_200": resident_pages_after_200,
            "resident_rows_after_200": resident_rows_after_200,
            "shrink_target_total": 50,
            "shrink_out_of_range_items": shrink_out_of_range,
            "resident_pages_after_shrink": resident_pages_after_shrink,
            "resident_rows_after_shrink": resident_rows_after_shrink,
            "active_scopes_after_clear": active_scopes_after_clear,
        }
    finally:
        cache.dispose()
        cache.deleteLater()
        _flush_qt(app, qcore_app_cls, qevent_cls)


def measure_interactions(samples: int) -> Dict[str, Any]:
    """Run high-frequency popup, 100k async search, and cache governance benchmarks."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    from qfluentwidgets.components.widgets.combo_box import ComboBox
    from qfluentwidgets.components.widgets.inputs_combos import MultiSelectionComboBox
    from qfluentwidgets.components.widgets.menu import MenuActionListWidget
    from examples.app_workflows.filter_batch_edit_app import measure_100k_filtered_search

    combo_1000 = _measure_popup_interaction(
        app=app,
        qcore_app_cls=QCoreApplication,
        qevent_cls=QEvent,
        menu_list_cls=MenuActionListWidget,
        make_combo=ComboBox,
        open_fn=lambda c: c._showComboMenu(),
        close_fn=lambda c: c._closeComboMenu(),
        count_fn=lambda c: c.dropMenu.view.count(),
        size=1000,
        samples=samples,
    )

    multi_combo_1000 = _measure_popup_interaction(
        app=app,
        qcore_app_cls=QCoreApplication,
        qevent_cls=QEvent,
        menu_list_cls=MenuActionListWidget,
        make_combo=MultiSelectionComboBox,
        open_fn=lambda c: c.showPopup(),
        close_fn=lambda c: c._dropMenu.close() if c._dropMenu is not None else None,
        count_fn=lambda c: c._dropMenu.view.count(),
        size=1000,
        samples=samples,
    )

    search_100k = measure_100k_filtered_search(
        queries=DEFAULT_SEARCH_QUERIES,
        page_size=100,
        max_cached_pages=MAX_RESIDENT_PAGES,
    )
    _flush_qt(app, QCoreApplication, QEvent)

    cache_gov = _measure_cache_governance(app, QCoreApplication, QEvent)

    return {
        "combo_1000": combo_1000,
        "multi_combo_1000": multi_combo_1000,
        "search_100k": search_100k,
        "cache_governance": cache_gov,
    }


def evaluate_gates(
    startup: Dict[str, Any],
    interactions: Dict[str, Any],
    *,
    tolerance_factor: float,
) -> Dict[str, Any]:
    """Evaluate strict hard invariants and tolerance-scaled timing gates."""
    checks: List[Dict[str, Any]] = []
    failures: List[str] = []

    def add_check(name: str, measured: Any, target: str, limit: str, ok: bool, hard: bool) -> None:
        checks.append(
            {
                "name": name,
                "measured": measured,
                "target": target,
                "limit": limit,
                "hard": hard,
                "ok": bool(ok),
            }
        )
        if not ok:
            kind = "hard invariant" if hard else "tolerance gate"
            failures.append(f"[{kind}] {name}: measured={measured}, limit={limit}")

    # Hard invariants (never scaled by tolerance_factor)
    loaded = startup.get("loaded_optional_deps", {})
    for dep in OPTIONAL_DEPS:
        is_loaded = bool(loaded.get(dep, False))
        add_check(f"lazy_import:{dep}", is_loaded, "false", "false", not is_loaded, hard=True)

    combo_adj = int(interactions["combo_1000"]["max_adjust_size_calls"])
    combo_inter = int(interactions["combo_1000"]["intermediate_adjust_size_calls"])
    add_check(
        "combo_1000_intermediate_adjust_size_calls",
        combo_inter,
        f"<= {MAX_INTERMEDIATE_ADJUST_SIZE_CALLS}",
        f"<= {MAX_INTERMEDIATE_ADJUST_SIZE_CALLS}",
        combo_inter <= MAX_INTERMEDIATE_ADJUST_SIZE_CALLS,
        hard=True,
    )
    add_check(
        "combo_1000_adjust_size_calls",
        combo_adj,
        f"<= {MAX_COMBO_ADJUST_SIZE_CALLS}",
        f"<= {MAX_COMBO_ADJUST_SIZE_CALLS}",
        combo_adj <= MAX_COMBO_ADJUST_SIZE_CALLS,
        hard=True,
    )

    multi_adj = int(interactions["multi_combo_1000"]["max_adjust_size_calls"])
    multi_inter = int(interactions["multi_combo_1000"]["intermediate_adjust_size_calls"])
    add_check(
        "multi_combo_1000_intermediate_adjust_size_calls",
        multi_inter,
        f"<= {MAX_INTERMEDIATE_ADJUST_SIZE_CALLS}",
        f"<= {MAX_INTERMEDIATE_ADJUST_SIZE_CALLS}",
        multi_inter <= MAX_INTERMEDIATE_ADJUST_SIZE_CALLS,
        hard=True,
    )
    add_check(
        "multi_combo_1000_adjust_size_calls",
        multi_adj,
        f"<= {MAX_MULTI_COMBO_ADJUST_SIZE_CALLS}",
        f"<= {MAX_MULTI_COMBO_ADJUST_SIZE_CALLS}",
        multi_adj <= MAX_MULTI_COMBO_ADJUST_SIZE_CALLS,
        hard=True,
    )

    search = interactions["search_100k"]
    res_pages = int(search["max_resident_pages"])
    res_rows = int(search["max_resident_rows"])
    add_check(
        "search_100k_resident_pages",
        res_pages,
        f"<= {MAX_RESIDENT_PAGES}",
        f"<= {MAX_RESIDENT_PAGES}",
        res_pages <= MAX_RESIDENT_PAGES,
        hard=True,
    )
    add_check(
        "search_100k_resident_rows",
        res_rows,
        f"<= {MAX_RESIDENT_ROWS}",
        f"<= {MAX_RESIDENT_ROWS}",
        res_rows <= MAX_RESIDENT_ROWS,
        hard=True,
    )

    cache = interactions["cache_governance"]
    active_scopes = int(cache["active_scopes_after_clear"])
    shrink_oor = int(cache["shrink_out_of_range_items"])
    add_check("cache_active_scopes_after_clear", active_scopes, "0", "0", active_scopes == 0, hard=True)
    add_check("cache_shrink_out_of_range_items", shrink_oor, "0", "0", shrink_oor == 0, hard=True)

    # Strict memory cap on Windows where working set is available
    ws_med = startup["ws_after_import_mib"]["median"]
    if ws_med is not None:
        add_check(
            "ws_after_import_mib",
            ws_med,
            f"<= {WS_AFTER_IMPORT_LIMIT_MIB} MiB",
            f"<= {WS_AFTER_IMPORT_LIMIT_MIB} MiB",
            float(ws_med) <= WS_AFTER_IMPORT_LIMIT_MIB,
            hard=True,
        )

    # Tolerance-scaled timing targets
    measured_timings: Dict[str, Optional[float]] = {
        "base_import_ms": startup["base_import_ms"]["median"],
        "import_plus_first_button_ms": startup["import_plus_first_button_ms"]["median"],
        "combo_1000_ms": interactions["combo_1000"]["open_median_ms"],
        "multi_combo_1000_ms": interactions["multi_combo_1000"]["open_median_ms"],
        "search_100k_init_ms": search["main_thread_init_median_ms"],
    }
    for key, base_target in TIMING_TARGETS_MS.items():
        val = measured_timings.get(key)
        limit = round(base_target * tolerance_factor, 2)
        ok = val is not None and float(val) <= limit
        add_check(
            key,
            val,
            f"<= {base_target} ms",
            f"<= {limit} ms",
            ok,
            hard=False,
        )

    return {
        "ok": len(failures) == 0,
        "tolerance_factor": float(tolerance_factor),
        "checks": checks,
        "failures": failures,
    }


def _build_flat_metrics(startup: Dict[str, Any], interactions: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "base_import_ms": startup["base_import_ms"]["median"],
        "first_button_ms": startup["first_button_ms"]["median"],
        "import_plus_first_button_ms": startup["import_plus_first_button_ms"]["median"],
        "ws_after_import_mib": startup["ws_after_import_mib"]["median"],
        "qfw_module_count": startup["qfw_module_count"],
        "combo_1000_ms": interactions["combo_1000"]["open_median_ms"],
        "multi_combo_1000_ms": interactions["multi_combo_1000"]["open_median_ms"],
        "search_100k_init_ms": interactions["search_100k"]["main_thread_init_median_ms"],
        "search_100k_e2e_ms": interactions["search_100k"]["end_to_end_median_ms"],
        "search_100k_max_stall_ms": interactions["search_100k"]["max_event_loop_stall_ms"],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3, help="Sample count per benchmark (default: 3).")
    parser.add_argument(
        "--tolerance-factor",
        type=float,
        default=1.25,
        help="Multiplier for base timing targets and trend regression checks (default: 1.25).",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        help="Optional prior benchmark JSON report to compute trend deltas/ratios.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output path for the JSON benchmark report.",
    )
    parser.add_argument(
        "--enforce-gates",
        action="store_true",
        help="Exit non-zero if any hard invariant or tolerance-scaled gate fails.",
    )
    parser.add_argument("--_startup-worker", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args._startup_worker:
        return _startup_worker(args._startup_worker)

    if args.samples < 1:
        parser.error("--samples must be >= 1")
    if args.tolerance_factor < 1.0:
        parser.error("--tolerance-factor must be >= 1.0")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    startup = measure_startup(samples=args.samples)
    interactions = measure_interactions(samples=args.samples)
    gates = evaluate_gates(startup, interactions, tolerance_factor=args.tolerance_factor)

    report: Dict[str, Any] = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "qt_qpa_platform": os.environ.get("QT_QPA_PLATFORM", ""),
            "samples": args.samples,
            "tolerance_factor": args.tolerance_factor,
        },
        "startup": startup,
        "interactions": interactions,
        "metrics": _build_flat_metrics(startup, interactions),
        "gates": gates,
    }

    if args.baseline is not None:
        baseline_data = json.loads(args.baseline.read_text(encoding="utf-8"))
        report["trend"] = compare_with_baseline(
            report,
            baseline_data,
            tolerance_factor=args.tolerance_factor,
        )
    else:
        report["trend"] = None

    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")

    # Print concise human-readable summary + JSON output status.
    m = report["metrics"]
    print(
        "M27 Benchmark Summary: "
        f"base_import={m['base_import_ms']}ms, "
        f"first_btn={m['first_button_ms']}ms, "
        f"import+btn={m['import_plus_first_button_ms']}ms, "
        f"ws={m['ws_after_import_mib']}MiB, "
        f"modules={m['qfw_module_count']}, "
        f"combo1k={m['combo_1000_ms']}ms (adj={interactions['combo_1000']['max_adjust_size_calls']}), "
        f"multi1k={m['multi_combo_1000_ms']}ms (adj={interactions['multi_combo_1000']['max_adjust_size_calls']}), "
        f"search100k_init={m['search_100k_init_ms']}ms, "
        f"gates_ok={gates['ok']}",
        flush=True,
    )
    if args.output is not None:
        print(f"Report written: {args.output.resolve()}", flush=True)
    if not gates["ok"]:
        for failure in gates["failures"]:
            print(f"FAIL: {failure}", file=sys.stderr, flush=True)

    if args.enforce_gates and not gates["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
