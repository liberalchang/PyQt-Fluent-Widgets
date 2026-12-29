# coding:utf-8
"""Reproducible startup, theme-switching, and Gallery page-switch benchmark.

Supports measuring the current worktree (single mode) or alternating between a
baseline ref/path and candidate path in isolated fresh Python subprocesses.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


REPO_ROOT = Path(__file__).resolve().parent.parent

MEASUREMENT_POLICY: Dict[str, Any] = {
    "event_flush": "processEvents + sendPostedEvents(DeferredDelete) x2",
    "deferred_delete_flush_points": [
        "after_first_button_delete_later",
        "before_page_switch_complete",
        "after_window_close_before_gc",
    ],
    "working_set_metric": "windows_working_set_size_mib" if sys.platform == "win32" else "unsupported",
    "symmetric_for_baseline": True,
}


def _flush_events(app, core_app_cls, event_cls) -> None:
    """Flush normal and DeferredDelete events symmetrically for baseline and candidate."""
    app.processEvents()
    core_app_cls.sendPostedEvents(None, event_cls.Type.DeferredDelete)
    app.processEvents()
    core_app_cls.sendPostedEvents(None, event_cls.Type.DeferredDelete)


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
        if kernel32.K32GetProcessMemoryInfo(
            handle, ctypes.byref(counters), counters.cb
        ):
            return int(counters.WorkingSetSize)
    except Exception:
        return None
    return None


def _mib(value: Optional[int]) -> Optional[float]:
    if value is None:
        return None
    return round(value / (1024 * 1024), 2)


def _summarize(values: List[float]) -> Dict[str, Any]:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return {"count": 0, "median": None, "min": None, "max": None, "first": None}
    return {
        "count": len(clean),
        "median": round(statistics.median(clean), 2),
        "min": round(min(clean), 2),
        "max": round(max(clean), 2),
        "first": round(clean[0], 2),
    }


def _run_worker(args: argparse.Namespace) -> int:
    """Execute one isolated benchmark sample and emit a single JSON line."""
    import gc

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    target_path = Path(args.target_path).resolve()
    if str(target_path) not in sys.path:
        sys.path.insert(0, str(target_path))

    # 1. Measure base import
    t0 = time.perf_counter()
    import qfluentwidgets  # noqa: F401
    t1 = time.perf_counter()
    import_ms = (t1 - t0) * 1000.0
    ws_after_import = _process_working_set_bytes()

    loaded_heavy = {
        "numpy": "numpy" in sys.modules,
        "PIL": "PIL" in sys.modules,
        "scipy": "scipy" in sys.modules,
        "colorthief": "colorthief" in sys.modules,
        "vispy": "vispy" in sys.modules,
        "PySide6.QtWebEngineWidgets": "PySide6.QtWebEngineWidgets" in sys.modules,
    }

    # Optional cache toggles (for ablation comparisons)
    from qfluentwidgets.common import style_sheet as _ss_mod
    from qfluentwidgets.common import icon as _icon_mod

    if args.disable_qss_cache and hasattr(_ss_mod, "setStyleSheetCacheEnabled"):
        _ss_mod.setStyleSheetCacheEnabled(False)
    if args.disable_svg_cache and hasattr(_icon_mod, "setSvgCacheEnabled"):
        _icon_mod.setSvgCacheEnabled(False)

    from PySide6.QtCore import QCoreApplication, QEvent, Qt, qVersion
    from PySide6.QtGui import QImage, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    # First button creation + paint + grab
    tb0 = time.perf_counter()
    btn = qfluentwidgets.PushButton("Benchmark")
    btn.resize(120, 36)
    btn.show()
    app.processEvents()
    _ = btn.grab()
    tb1 = time.perf_counter()
    first_button_ms = (tb1 - tb0) * 1000.0
    btn.close()
    btn.deleteLater()
    _flush_events(app, QCoreApplication, QEvent)

    # First SVG icon render cost
    ts0 = time.perf_counter()
    svg_pm = qfluentwidgets.FluentIcon.HOME.icon().pixmap(24, 24)
    img = QImage(24, 24, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    qfluentwidgets.FluentIcon.HOME.render(p, img.rect())
    p.end()
    ts1 = time.perf_counter()
    first_svg_ms = (ts1 - ts0) * 1000.0 if not svg_pm.isNull() else None

    # Repeat SVG render (same size & icon)
    tsr0 = time.perf_counter()
    for _ in range(20):
        p = QPainter(img)
        qfluentwidgets.FluentIcon.HOME.render(p, img.rect())
        p.end()
    tsr1 = time.perf_counter()
    repeat_svg_20_ms = (tsr1 - tsr0) * 1000.0

    # Import Gallery window module
    tg0 = time.perf_counter()
    from examples.liber_gallery.gallery_window import LiberGalleryWindow
    tg1 = time.perf_counter()
    gallery_import_ms = (tg1 - tg0) * 1000.0

    # Optional cache mode for Gallery
    gallery_kwargs: Dict[str, Any] = {}
    if args.gallery_cache_mode and args.gallery_cache_mode != "default":
        gallery_kwargs["cacheMode"] = args.gallery_cache_mode

    # Gallery construction (default file-manager-page)
    tc0 = time.perf_counter()
    try:
        win = LiberGalleryWindow(**gallery_kwargs)
    except TypeError:
        win = LiberGalleryWindow()
    tc1 = time.perf_counter()
    gallery_construct_ms = (tc1 - tc0) * 1000.0

    # First show + processEvents + grab
    tsh0 = time.perf_counter()
    win.show()
    app.processEvents()
    _ = win.grab()
    tsh1 = time.perf_counter()
    gallery_first_show_ms = (tsh1 - tsh0) * 1000.0
    ws_after_first_show = _process_working_set_bytes()

    # Theme switching (3 switches)
    theme_switch_ms: List[float] = []
    for i in range(args.theme_switches):
        target_theme = (
            qfluentwidgets.Theme.DARK if i % 2 == 0 else qfluentwidgets.Theme.LIGHT
        )
        tt0 = time.perf_counter()
        if args.lazy_theme:
            qfluentwidgets.setTheme(target_theme, lazy=True)
        else:
            qfluentwidgets.setTheme(target_theme)
        app.processEvents()
        _ = win.grab()
        tt1 = time.perf_counter()
        theme_switch_ms.append((tt1 - tt0) * 1000.0)

    # Restore light theme before page switches
    qfluentwidgets.setTheme(qfluentwidgets.Theme.LIGHT, lazy=bool(args.lazy_theme))
    app.processEvents()

    # Page switch rounds: number-box -> fluent-data-grid -> file-manager-page
    route_order = ("number-box", "fluent-data-grid", "file-manager-page")
    page_times: Dict[str, List[float]] = {eid: [] for eid in route_order}
    for _r in range(args.page_rounds):
        for eid in route_order:
            tp0 = time.perf_counter()
            win.selectEntry(eid)
            app.processEvents()
            _ = win.grab()
            _flush_events(app, QCoreApplication, QEvent)
            tp1 = time.perf_counter()
            page_times[eid].append((tp1 - tp0) * 1000.0)

    ws_after_switches = _process_working_set_bytes()

    # First blur cost (explicit call after base measurements so it never skews startup!)
    first_blur_ms: Optional[float] = None
    repeat_blur_ms: Optional[float] = None
    blur_available = False
    if not args.skip_blur:
        src_pm = QPixmap(160, 120)
        src_pm.fill(Qt.blue)
        from qfluentwidgets.components.widgets.acrylic_label import (
            gaussianBlur,
            checkAcrylicAvailability,
        )
        tb_0 = time.perf_counter()
        blurred = gaussianBlur(src_pm, blurRadius=6, blurPicSize=(120, 90))
        tb_1 = time.perf_counter()
        first_blur_ms = (tb_1 - tb_0) * 1000.0 if not blurred.isNull() else None
        blur_available = bool(checkAcrylicAvailability())

        tb_2 = time.perf_counter()
        _ = gaussianBlur(src_pm, blurRadius=6, blurPicSize=(120, 90))
        tb_3 = time.perf_counter()
        repeat_blur_ms = (tb_3 - tb_2) * 1000.0

    lifecycle_stats = (
        win.lifecycleStats() if hasattr(win, "lifecycleStats") else None
    )

    # Window close / cleanup timing
    tcl0 = time.perf_counter()
    win.close()
    _flush_events(app, QCoreApplication, QEvent)
    gc.collect()
    tcl1 = time.perf_counter()
    close_ms = (tcl1 - tcl0) * 1000.0

    qss_stats = (
        _ss_mod.styleSheetCacheStats()
        if hasattr(_ss_mod, "styleSheetCacheStats")
        else None
    )
    svg_stats = (
        _icon_mod.svgCacheStats()
        if hasattr(_icon_mod, "svgCacheStats")
        else None
    )

    sample = {
        "label": args.label,
        "target_path": str(target_path),
        "package_file": qfluentwidgets.__file__,
        "python": platform.python_version(),
        "qt": qVersion(),
        "platform": os.environ.get("QT_QPA_PLATFORM", ""),
        "cache_mode": args.gallery_cache_mode,
        "lazy_theme": bool(args.lazy_theme),
        "disable_qss_cache": bool(args.disable_qss_cache),
        "disable_svg_cache": bool(args.disable_svg_cache),
        "loaded_after_base_import": loaded_heavy,
        "metrics_ms": {
            "base_import": round(import_ms, 2),
            "first_button": round(first_button_ms, 2),
            "first_svg": round(first_svg_ms, 2) if first_svg_ms is not None else None,
            "repeat_svg_20": round(repeat_svg_20_ms, 2),
            "gallery_import": round(gallery_import_ms, 2),
            "gallery_construct": round(gallery_construct_ms, 2),
            "gallery_first_show": round(gallery_first_show_ms, 2),
            "theme_switches": [round(x, 2) for x in theme_switch_ms],
            "theme_first": round(theme_switch_ms[0], 2) if theme_switch_ms else None,
            "page_number_box": [round(x, 2) for x in page_times["number-box"]],
            "page_fluent_data_grid": [round(x, 2) for x in page_times["fluent-data-grid"]],
            "page_file_manager": [round(x, 2) for x in page_times["file-manager-page"]],
            "first_blur": round(first_blur_ms, 2) if first_blur_ms is not None else None,
            "repeat_blur": round(repeat_blur_ms, 2) if repeat_blur_ms is not None else None,
            "close_cleanup": round(close_ms, 2),
        },
        "blur_available": blur_available,
        "working_set_mib": {
            "after_import": _mib(ws_after_import),
            "after_first_show": _mib(ws_after_first_show),
            "after_switches": _mib(ws_after_switches),
        },
        "cache_stats": {
            "qss": qss_stats,
            "svg": svg_stats,
        },
        "lifecycle_stats": lifecycle_stats,
        "measurement_policy": MEASUREMENT_POLICY,
    }
    print(json.dumps(sample, ensure_ascii=False))
    return 0


def _git_head(path: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return out.strip()
    except Exception:
        return "unknown"


def _aggregate(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    theme_all: List[float] = []
    nb_all: List[float] = []
    dg_all: List[float] = []
    fm_all: List[float] = []
    for s in samples:
        m = s["metrics_ms"]
        theme_all.extend(m["theme_switches"])
        nb_all.extend(m["page_number_box"])
        dg_all.extend(m["page_fluent_data_grid"])
        fm_all.extend(m["page_file_manager"])

    return {
        "sample_count": len(samples),
        "base_import_ms": _summarize([s["metrics_ms"]["base_import"] for s in samples]),
        "ws_after_import_mib": _summarize([s["working_set_mib"]["after_import"] for s in samples]),
        "ws_after_first_show_mib": _summarize([s["working_set_mib"]["after_first_show"] for s in samples]),
        "ws_after_switches_mib": _summarize([s["working_set_mib"]["after_switches"] for s in samples]),
        "first_button_ms": _summarize([s["metrics_ms"]["first_button"] for s in samples]),
        "first_svg_ms": _summarize([s["metrics_ms"]["first_svg"] for s in samples]),
        "repeat_svg_20_ms": _summarize([s["metrics_ms"]["repeat_svg_20"] for s in samples]),
        "gallery_import_ms": _summarize([s["metrics_ms"]["gallery_import"] for s in samples]),
        "gallery_construct_ms": _summarize([s["metrics_ms"]["gallery_construct"] for s in samples]),
        "gallery_first_show_ms": _summarize([s["metrics_ms"]["gallery_first_show"] for s in samples]),
        "theme_first_ms": _summarize([s["metrics_ms"]["theme_first"] for s in samples]),
        "theme_switch_ms": _summarize(theme_all),
        "page_number_box_ms": _summarize(nb_all),
        "page_fluent_data_grid_ms": _summarize(dg_all),
        "page_file_manager_ms": _summarize(fm_all),
        "first_blur_ms": _summarize([s["metrics_ms"]["first_blur"] for s in samples]),
        "repeat_blur_ms": _summarize([s["metrics_ms"]["repeat_blur"] for s in samples]),
        "close_cleanup_ms": _summarize([s["metrics_ms"]["close_cleanup"] for s in samples]),
        # A later worker loading an optional dependency must also fail the gate.
        "loaded_after_base_import": {
            module: any(s["loaded_after_base_import"][module] for s in samples)
            for module in (samples[0]["loaded_after_base_import"] if samples else ())
        },
    }


def _spawn_sample(
    python_exe: str,
    script_path: Path,
    *,
    label: str,
    target_path: Path,
    theme_switches: int,
    page_rounds: int,
    lazy_theme: bool,
    disable_qss_cache: bool,
    disable_svg_cache: bool,
    gallery_cache_mode: str,
    skip_blur: bool,
) -> Dict[str, Any]:
    cmd = [
        python_exe,
        "-B",
        str(script_path),
        "--worker",
        "--label",
        label,
        "--target-path",
        str(target_path),
        "--theme-switches",
        str(theme_switches),
        "--page-rounds",
        str(page_rounds),
        "--gallery-cache-mode",
        gallery_cache_mode,
    ]
    if lazy_theme:
        cmd.append("--lazy-theme")
    if disable_qss_cache:
        cmd.append("--disable-qss-cache")
    if disable_svg_cache:
        cmd.append("--disable-svg-cache")
    if skip_blur:
        cmd.append("--skip-blur")

    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONPATH"] = str(target_path)
    env["PYTHONUTF8"] = "1"

    proc = subprocess.run(
        cmd,
        cwd=str(target_path),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Worker failed ({label}, rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
    if not lines:
        raise RuntimeError(f"No JSON output from worker ({label}):\n{proc.stdout}\n{proc.stderr}")
    return json.loads(lines[-1])


def _print_summary(report: Dict[str, Any]) -> None:
    print(f"=== M11 Benchmark Report ({report['timestamp']}) ===")
    print(f"Python {report['python']} | OS {report['os']} | Seed {report['seed']}")
    rows = [
        ("base_import_ms", "基础导入 (ms)"),
        ("ws_after_import_mib", "导入后工作集 (MiB)"),
        ("first_button_ms", "首次按钮创建与绘制 (ms)"),
        ("gallery_import_ms", "Gallery 导入 (ms)"),
        ("gallery_construct_ms", "Gallery 构造 (ms)"),
        ("gallery_first_show_ms", "Gallery 首显 (ms)"),
        ("theme_switch_ms", "深浅切换 (ms)"),
        ("page_number_box_ms", "NumberBox 切换 (ms)"),
        ("page_fluent_data_grid_ms", "FluentDataGrid 切换 (ms)"),
        ("page_file_manager_ms", "文件管理页切换 (ms)"),
        ("first_svg_ms", "首次 SVG (ms)"),
        ("repeat_svg_20_ms", "重复 20x SVG (ms)"),
        ("first_blur_ms", "首次模糊 (ms)"),
        ("repeat_blur_ms", "重复模糊 (ms)"),
        ("close_cleanup_ms", "关闭清理 (ms)"),
        ("ws_after_switches_mib", "切换后工作集 (MiB)"),
    ]
    groups = list(report["groups"].keys())
    header = f"{'指标':<24}" + "".join(f"{g:>22}" for g in groups)
    print(header)
    print("-" * len(header))
    for key, label in rows:
        line = f"{label:<24}"
        for g in groups:
            stat = report["groups"][g]["summary"][key]
            if stat["median"] is None:
                cell = "n/a"
            else:
                cell = f"{stat['median']} ({stat['min']}~{stat['max']})"
            line += f"{cell:>22}"
        print(line)
    print("\n基础导入后已加载重依赖:")
    for g in groups:
        loaded = report["groups"][g]["summary"].get("loaded_after_base_import", {})
        print(f"  {g}: {loaded}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="PySide6-Fluent-Widgets-Liber M11 benchmark")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--label", default="candidate")
    parser.add_argument("--target-path", default=str(REPO_ROOT))
    parser.add_argument("--baseline-path", default=None, help="Optional second source path to alternate against")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--theme-switches", type=int, default=3)
    parser.add_argument("--page-rounds", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261225)
    parser.add_argument("--lazy-theme", action="store_true")
    parser.add_argument("--disable-qss-cache", action="store_true")
    parser.add_argument("--disable-svg-cache", action="store_true")
    parser.add_argument(
        "--gallery-cache-mode",
        default="default",
        choices=("default", "none", "state", "lru"),
    )
    parser.add_argument("--skip-blur", action="store_true")
    parser.add_argument("--output", default=None, help="Optional JSON output path")
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args(argv)

    if args.worker:
        return _run_worker(args)

    script_path = Path(__file__).resolve()
    cand_path = Path(args.target_path).resolve()
    targets: List[tuple[str, Path]] = [(args.label, cand_path)]
    if args.baseline_path:
        base_path = Path(args.baseline_path).resolve()
        targets.insert(0, ("baseline", base_path))

    # Build alternating schedule deterministically by seed
    rng = random.Random(args.seed)
    schedule: List[tuple[str, Path]] = []
    for _ in range(args.samples):
        round_items = list(targets)
        rng.shuffle(round_items)
        schedule.extend(round_items)

    grouped_samples: Dict[str, List[Dict[str, Any]]] = {name: [] for name, _ in targets}
    for idx, (name, path) in enumerate(schedule, 1):
        print(f"[{idx}/{len(schedule)}] running {name} ({path}) ...", flush=True)
        sample = _spawn_sample(
            args.python,
            script_path,
            label=name,
            target_path=path,
            theme_switches=args.theme_switches,
            page_rounds=args.page_rounds,
            lazy_theme=args.lazy_theme if name != "baseline" else False,
            disable_qss_cache=args.disable_qss_cache if name != "baseline" else False,
            disable_svg_cache=args.disable_svg_cache if name != "baseline" else False,
            gallery_cache_mode=args.gallery_cache_mode if name != "baseline" else "default",
            skip_blur=args.skip_blur,
        )
        grouped_samples[name].append(sample)

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "os": platform.platform(),
        "python": platform.python_version(),
        "seed": args.seed,
        "samples_per_group": args.samples,
        "theme_switches": args.theme_switches,
        "page_rounds": args.page_rounds,
        "measurement_policy": MEASUREMENT_POLICY,
        "groups": {
            name: {
                "path": str(path),
                "commit": _git_head(path),
                "summary": _aggregate(grouped_samples[name]),
                "samples": grouped_samples[name],
            }
            for name, path in targets
        },
    }

    _print_summary(report)

    out_path = Path(args.output) if args.output else Path(tempfile.mkdtemp(prefix="m11_bench_")) / "report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved JSON report to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
