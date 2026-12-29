"""Reproduce the M18 Gallery teardown failures in fresh Qt processes.

From the checkout, run python scripts/verify_m18_stability.py --rounds 20.
Use --full to include one run of the non-interactive regression suites.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOCUS = ("test_gallery_material_chrome.py", "test_m9_doc_gaps.py")
SUITES = re.compile(
    r"test_(?:m\d+_.+|controls_.+|gallery_.+|drawingview_.+|workbench_.+|"
    r"material_.+|native_frame_theme|p1_popup_material|p2_data_and_pro_material|"
    r"window_material_acceptance)\.py"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--full", action="store_true")
    parser.add_argument(
        "--output", type=Path, help="New directory for logs and summary.json"
    )
    args = parser.parse_args()
    if args.jobs < 1 or args.rounds < 0 or (not args.full and not args.rounds):
        parser.error("Use positive jobs and at least one round or --full")
    if args.output:
        out = args.output.resolve()
        out.mkdir(parents=True)
    else:
        out = Path(tempfile.mkdtemp(prefix="m18-"))
    print(f"Logs: {out}", flush=True)
    tasks = [
        (mode, i, name)
        for i in range(1, args.rounds + 1)
        for mode in ("default", "empty")
        for name in FOCUS
    ]
    if args.full:
        files = sorted(
            p.name
            for p in (ROOT / "tests").glob("test_*.py")
            if SUITES.fullmatch(p.name)
        )
        if not set(FOCUS).issubset(files):
            parser.error("Missing Gallery regression suites")
        tasks.extend(("full", 1, name) for name in files)

    def run(task):
        mode, i, name = task
        log = out / f"{mode}-{i:02d}-{Path(name).stem}.log"
        env = dict(
            os.environ,
            QT_QPA_PLATFORM="offscreen",
            PYTHONUTF8="1",
            PYTHONPATH=str(ROOT),
        )
        env.pop("PYTHONPYCACHEPREFIX", None)
        if mode == "empty":
            env["PYTHONPYCACHEPREFIX"] = str(log.with_suffix(".cache"))
        command = [
            sys.executable,
            "-B",
            "-X",
            "faulthandler",
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-p",
            name,
            "-v",
        ]
        with log.open("wb") as stream:
            try:
                code = subprocess.run(
                    command,
                    cwd=ROOT,
                    env=env,
                    timeout=240,
                    check=False,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                ).returncode
            except subprocess.TimeoutExpired:
                code = None
        text = log.read_text(encoding="utf-8", errors="replace")
        summary = re.search(r"^Ran (\d+) tests? in ", text, re.MULTILINE)
        skipped = re.search(r"skipped=(\d+)", text)
        count = int(summary[1]) if summary else 0
        result = {
            "log": log.name,
            "exitCode": code,
            "count": count,
            "skipped": int(skipped[1]) if skipped else 0,
        }
        result["ok"] = (
            code == 0
            and count > 0
            and (mode == "full" or not result["skipped"])
            and bool(re.search(r"^OK(?:\s|$)", text, re.MULTILINE))
        )
        print(result, flush=True)
        if not result["ok"]:
            print(text[-3000:], flush=True)
        return result

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run, tasks))
    (out / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
