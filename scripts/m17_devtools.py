# coding:utf-8
"""Unified M17 developer ecosystem CLI: validation, docs check, examples, templates, release dry-run.

Purely offline by default: never uploads packages, creates git tags, or mutates
the repository's tracked ``docs/site/`` directory unless explicitly asked.

Subcommands:
    validate          Validate versioned metadata, docs linkage, API modules/snippets, M12 manifest diff & runtime catalog.
    catalog-map       Build and validate the unified 294-item runtime catalog mapping (with optional --verify-previews).
    api-diff          Generate API comparison / diff report against tests/fixtures/m12_public_api_manifest.json.
    docs-check        Run docs sync + SEO static generator twice in a temp copy & verify idempotency + links.
    run-examples      Execute generated runnable programs in isolated offscreen subprocesses.
    scaffold          Generate runnable project templates (minimal, file-manager, scene-3d, ai-assistant).
    release-dry-run   Build candidate release manifest, verify optional M10 wheel, installer dry-run & optional smoke.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.liber_gallery.dev_metadata import (
    DEFAULT_API_MANIFEST_PATH,
    DOCS_SITE_DIR,
    build_runtime_catalog_map,
    build_versioned_metadata,
    compare_api_with_manifest,
    format_api_diff_markdown,
    read_git_commit,
    read_static_version,
    validate_metadata,
    validate_runtime_catalog_map,
    verify_runtime_previews,
)
from examples.liber_gallery.property_schemas import (
    PROPERTY_SCHEMAS,
    generate_full_program,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dir_digest_map(root: Path, rel_paths: Sequence[Path]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for rp in sorted(rel_paths, key=lambda p: p.as_posix()):
        full = root / rp
        if full.is_file():
            out[rp.as_posix()] = _sha256_file(full)
    return out


def _package_version_range(version: str) -> str:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", str(version or "1.0.0"))
    if not m:
        return ">=1.11.0,<2.0.0"
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return f">={major}.{minor}.{patch},<{major + 1}.0.0"


def _write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


# ---------------------------------------------------------------------------
# Subcommand 1: validate & api-diff
# ---------------------------------------------------------------------------
def run_validate(
    repo_root: Path = REPO_ROOT,
    *,
    manifest_path: Optional[Path] = None,
) -> Dict[str, Any]:
    meta = build_versioned_metadata(repo_root=repo_root)
    return validate_metadata(
        meta,
        check_docs=True,
        check_api=True,
        check_api_manifest=True,
        check_runtime_catalog=True,
        manifest_path=manifest_path,
        repo_root=repo_root,
    )


def run_catalog_map(
    repo_root: Path = REPO_ROOT,
    *,
    manifest_path: Optional[Path] = None,
    verify_previews: bool = False,
) -> Dict[str, Any]:
    runtime_map = build_runtime_catalog_map(repo_root=repo_root)
    validation = validate_runtime_catalog_map(
        runtime_map,
        manifest_path=manifest_path,
        repo_root=repo_root,
    )
    preview_report: Optional[Dict[str, Any]] = None
    if verify_previews:
        preview_report = verify_runtime_previews()
    ok = bool(validation["ok"]) and (preview_report is None or bool(preview_report["ok"]))
    report: Dict[str, Any] = {
        "ok": ok,
        "schemaVersion": runtime_map["schemaVersion"],
        "packageVersion": runtime_map["packageVersion"],
        "gitCommit": runtime_map["gitCommit"],
        "totalItems": runtime_map["totalItems"],
        "parentEntryCount": runtime_map["parentEntryCount"],
        "devMetadataNavCount": runtime_map["devMetadataNavCount"],
        "originCounts": runtime_map["originCounts"],
        "validation": validation,
        "items": runtime_map["items"],
    }
    if preview_report is not None:
        report["previewVerification"] = preview_report
    return report


def run_api_diff(
    repo_root: Path = REPO_ROOT,
    *,
    manifest_path: Path = DEFAULT_API_MANIFEST_PATH,
) -> Dict[str, Any]:
    meta = build_versioned_metadata(repo_root=repo_root)
    return compare_api_with_manifest(meta, manifest_path=manifest_path, repo_root=repo_root)


# ---------------------------------------------------------------------------
# Installer plan inspection & optional gallery_entry smoke (P1-9 / M17.4)
# ---------------------------------------------------------------------------
def _read_installer_constants(installer_script: Path) -> Dict[str, Optional[str]]:
    constants: Dict[str, Optional[str]] = {
        "APP_DISPLAY_VERSION": None,
        "APP_NUMERIC_VERSION": None,
        "EXE_NAME": None,
    }
    if not installer_script.is_file():
        return constants
    try:
        tree = ast.parse(installer_script.read_text(encoding="utf-8"), filename=str(installer_script))
    except (OSError, SyntaxError):
        return constants
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in constants:
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        constants[tgt.id] = node.value.value
    return constants


def inspect_installer_plan(
    repo_root: Path = REPO_ROOT,
    *,
    python_exe: Optional[str] = None,
    expected_version: Optional[str] = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    """Inspect packaging/build_gallery_installer.py and run its safe --dry-run check."""
    py = python_exe or sys.executable
    installer_script = repo_root / "packaging" / "build_gallery_installer.py"
    entry_script = repo_root / "packaging" / "gallery_entry.py"
    iss_script = repo_root / "packaging" / "installer" / "gallery.iss"

    exists_map = {
        "buildScript": installer_script.is_file(),
        "entryScript": entry_script.is_file(),
        "issScript": iss_script.is_file(),
    }
    nuitka_available = importlib.util.find_spec("nuitka") is not None
    constants = _read_installer_constants(installer_script)
    installer_ver = constants.get("APP_DISPLAY_VERSION")
    version_aligned = (expected_version is None) or (installer_ver == expected_version)

    iscc_path: Optional[str] = None
    dry_run_ok = False
    dry_run_rc: Optional[int] = None
    dry_run_tail = ""
    errors: List[str] = []

    if not all(exists_map.values()):
        missing = [k for k, ok in exists_map.items() if not ok]
        errors.append(f"missing packaging files: {missing}")
    else:
        try:
            proc = subprocess.run(
                [py, "-B", str(installer_script), "--dry-run", "--python", py],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            dry_run_rc = proc.returncode
            dry_run_ok = proc.returncode == 0
            combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
            dry_run_tail = combined.strip()[-800:]
            m = re.search(r"(?m)^ISCC\s*:\s*(.+)$", proc.stdout or "")
            if m:
                val = m.group(1).strip()
                if val and val != "(not found)":
                    iscc_path = val
            if not dry_run_ok:
                errors.append(f"build_gallery_installer.py --dry-run failed (rc={proc.returncode})")
        except Exception as exc:
            errors.append(f"build_gallery_installer.py --dry-run error: {exc}")

    if not version_aligned:
        errors.append(
            f"installer APP_DISPLAY_VERSION '{installer_ver}' != package version '{expected_version}'"
        )

    iscc_available = bool(iscc_path)
    if errors:
        status = "error"
    elif nuitka_available and iscc_available:
        status = "dry_run_ready"
    elif not nuitka_available:
        status = "degraded_missing_nuitka"
    else:
        status = "degraded_missing_iscc"

    return {
        "status": status,
        "built": False,
        "installed": False,
        "filesPresent": exists_map,
        "displayVersion": installer_ver,
        "numericVersion": constants.get("APP_NUMERIC_VERSION"),
        "exeName": constants.get("EXE_NAME"),
        "versionAligned": version_aligned,
        "nuitkaAvailable": nuitka_available,
        "isccAvailable": iscc_available,
        "isccPath": iscc_path,
        "dryRunOk": dry_run_ok,
        "dryRunReturnCode": dry_run_rc,
        "dryRunExcerpt": dry_run_tail,
        "errors": errors,
        "note": "Only --dry-run command inspection was executed; Nuitka compilation and Inno Setup packaging were not run.",
    }


def run_gallery_entry_smoke(
    repo_root: Path = REPO_ROOT,
    *,
    python_exe: Optional[str] = None,
    items_only: bool = False,
    output_report: Optional[Path] = None,
    timeout: int = 180,
) -> Dict[str, Any]:
    """Run packaging/gallery_entry.py --smoke-report in an isolated offscreen subprocess."""
    py = python_exe or sys.executable
    entry_script = repo_root / "packaging" / "gallery_entry.py"
    if not entry_script.is_file():
        return {
            "status": "error",
            "ok": False,
            "ran": False,
            "error": f"gallery_entry.py not found: {entry_script}",
        }

    with tempfile.TemporaryDirectory(prefix="m17_gallery_smoke_") as tmp:
        report_path = output_report if output_report is not None else (Path(tmp) / "gallery-smoke.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [py, "-B", str(entry_script), "--smoke-report", str(report_path)]
        if items_only:
            cmd.append("--smoke-items-only")
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUTF8"] = "1"
        existing_py_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{repo_root}{os.pathsep}{existing_py_path}" if existing_py_path else str(repo_root)
        )
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(Path(tmp)),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "status": "timeout",
                "ok": False,
                "ran": True,
                "itemsOnly": items_only,
                "error": f"gallery_entry.py smoke timed out after {timeout}s",
            }
        except Exception as exc:
            return {
                "status": "error",
                "ok": False,
                "ran": False,
                "error": str(exc),
            }

        payload: Dict[str, Any] = {}
        if report_path.is_file():
            try:
                payload = json.loads(report_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {}

        ok = proc.returncode == 0 and bool(payload) and not (payload.get("errors") or [])
        return {
            "status": "passed" if ok else "failed_or_partial",
            "ok": ok,
            "ran": True,
            "itemsOnly": items_only,
            "returncode": proc.returncode,
            "mode": payload.get("mode"),
            "totalEntries": payload.get("total_entries"),
            "switchedOk": payload.get("switched_ok"),
            "officialEmbeddedOk": payload.get("official_embedded_ok"),
            "itemsCheck": payload.get("items_check"),
            "vispy": payload.get("vispy"),
            "echarts": payload.get("echarts"),
            "errors": list(payload.get("errors") or []),
            "stderrTail": (proc.stderr or "").strip()[-400:],
            "reportPath": str(output_report) if output_report is not None else None,
        }


# ---------------------------------------------------------------------------
# Subcommand 2: docs-check (isolated temp copy, double run idempotency + links)
# ---------------------------------------------------------------------------
def _check_static_relative_links(site_dir: Path) -> List[str]:
    broken: List[str] = []
    pages_dir = site_dir / "pages"
    if not pages_dir.exists():
        return ["missing pages/ directory"]
    attr_re = re.compile(r"""(?:href|src)="([^"#?:]+)(?:#[^"]*)?\"""" )
    for html_file in sorted(pages_dir.glob("*.html")):
        content = html_file.read_text(encoding="utf-8")
        for target in attr_re.findall(content):
            if target.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            resolved = (html_file.parent / target).resolve()
            try:
                resolved.relative_to(site_dir.resolve())
            except ValueError:
                broken.append(f"{html_file.name}: escapes site root -> {target}")
                continue
            if not resolved.exists():
                broken.append(f"{html_file.name}: missing target -> {target}")
    return broken


def run_docs_check(docs_site_dir: Path = DOCS_SITE_DIR) -> Dict[str, Any]:
    """Run docs sync + generate_seo.mjs twice in an isolated temporary copy."""
    from scripts.sync_liber_docs import sync_asset_dims, write_data_liber_js

    if not docs_site_dir.exists():
        return {"ok": False, "errors": [f"docs/site not found: {docs_site_dir}"], "idempotent": False}

    with tempfile.TemporaryDirectory(prefix="m17_docs_check_") as tmp:
        tmp_site = Path(tmp) / "site"
        shutil.copytree(docs_site_dir, tmp_site)

        def _generate_once() -> Dict[str, str]:
            write_data_liber_js(tmp_site / "data-liber.js")
            sync_asset_dims(tmp_site / "asset-dims.js", tmp_site / "assets" / "liber")
            seo_script = tmp_site / "scripts" / "generate_seo.mjs"
            node_exe = shutil.which("node")
            if node_exe and seo_script.exists():
                res = subprocess.run(
                    [node_exe, str(seo_script)],
                    cwd=str(tmp_site),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=30,
                    check=False,
                )
                if res.returncode != 0:
                    raise RuntimeError(f"generate_seo.mjs failed: {res.stderr or res.stdout}")
            tracked_rels = [
                Path("data-liber.js"),
                Path("asset-dims.js"),
                Path("sitemap.xml"),
                Path("robots.txt"),
                Path("index.html"),
            ]
            pages_dir = tmp_site / "pages"
            if pages_dir.exists():
                tracked_rels.extend(
                    p.relative_to(tmp_site) for p in sorted(pages_dir.glob("*.html"))
                )
            return _dir_digest_map(tmp_site, tracked_rels)

        errors: List[str] = []
        node_available = shutil.which("node") is not None
        try:
            digests_1 = _generate_once()
            digests_2 = _generate_once()
        except Exception as exc:
            return {"ok": False, "errors": [str(exc)], "idempotent": False, "nodeAvailable": node_available}

        diff_files = [k for k in sorted(set(digests_1) | set(digests_2)) if digests_1.get(k) != digests_2.get(k)]
        if diff_files:
            errors.append(f"non-idempotent outputs across repeated generation: {diff_files}")

        broken_links = _check_static_relative_links(tmp_site)
        if broken_links:
            errors.extend(broken_links[:20])

        return {
            "ok": len(errors) == 0,
            "idempotent": len(diff_files) == 0,
            "nodeAvailable": node_available,
            "checkedFiles": len(digests_2),
            "brokenLinkCount": len(broken_links),
            "errors": errors,
        }


# ---------------------------------------------------------------------------
# Subcommand 3: run-examples (isolated subprocess, real show/close execution)
# ---------------------------------------------------------------------------
def _build_offscreen_runner_wrapper(script_path: Path, *, close_after_ms: int = 80) -> str:
    return (
        "import os, runpy, sys\n"
        "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
        "from PySide6.QtCore import QTimer\n"
        "from PySide6.QtWidgets import QApplication\n"
        "import fluentkit\n"
        "print('__IMPORT_PATH__=' + str(getattr(fluentkit, '__file__', '')), flush=True)\n"
        "app = QApplication.instance() or QApplication(sys.argv)\n"
        f"QTimer.singleShot({int(close_after_ms)}, app.quit)\n"
        f"runpy.run_path({str(script_path)!r}, run_name='__main__')\n"
    )


def _extract_wheel_to_dir(wheel_path: Path, target_dir: Path) -> Dict[str, Any]:
    """Extract a wheel archive into a temporary isolated directory and inspect key contents."""
    if not wheel_path.exists():
        raise FileNotFoundError(f"Wheel not found: {wheel_path}")
    sha256 = _sha256_file(wheel_path)
    with zipfile.ZipFile(wheel_path, "r") as zf:
        names = zf.namelist()
        meta_files = [n for n in names if n.endswith(".dist-info/METADATA")]
        version = None
        if meta_files:
            meta_text = zf.read(meta_files[0]).decode("utf-8", errors="replace")
            m = re.search(r"(?m)^Version:\s*(\S+)", meta_text)
            if m:
                version = m.group(1)
        has_rc = any(n.startswith("fluentkit/_rc/") for n in names)
        has_chat_web = any(n.startswith("fluentkit/components/chat_web/web/") for n in names)
        py_files = [n for n in names if n.startswith("fluentkit/") and n.endswith(".py")]
        zf.extractall(target_dir)
    return {
        "wheel": str(wheel_path),
        "filename": wheel_path.name,
        "sha256": sha256,
        "version": version,
        "pyFileCount": len(py_files),
        "hasResources": has_rc,
        "hasChatWeb": has_chat_web,
        "totalEntries": len(names),
    }


def run_examples(
    *,
    example_ids: Optional[Sequence[str]] = None,
    python_exe: Optional[str] = None,
    wheel_path: Optional[Path] = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    """Execute generated full-program examples in isolated offscreen subprocesses."""
    py = python_exe or sys.executable
    targets = list(example_ids) if example_ids else list(PROPERTY_SCHEMAS.keys())
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="m17_examples_") as tmp:
        tmp_dir = Path(tmp)
        wheel_info: Optional[Dict[str, Any]] = None
        pythonpath_dir = REPO_ROOT
        if wheel_path is not None:
            site_dir = tmp_dir / "wheel_site"
            site_dir.mkdir(parents=True, exist_ok=True)
            wheel_info = _extract_wheel_to_dir(wheel_path, site_dir)
            pythonpath_dir = site_dir

        run_cwd = tmp_dir / "cwd_outside_repo"
        run_cwd.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        existing_py_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{pythonpath_dir}{os.pathsep}{existing_py_path}" if existing_py_path else str(pythonpath_dir)
        )

        for eid in targets:
            schema = PROPERTY_SCHEMAS.get(eid)
            if schema is None:
                results.append({"id": eid, "ok": False, "error": f"unknown example schema: {eid}"})
                continue
            code = generate_full_program(schema, schema.defaults())
            script_path = tmp_dir / f"example_{eid}.py"
            script_path.write_text(code, encoding="utf-8", newline="\n")
            wrapper = _build_offscreen_runner_wrapper(script_path)
            wrapper_path = tmp_dir / f"run_{eid}.py"
            wrapper_path.write_text(wrapper, encoding="utf-8", newline="\n")

            res = subprocess.run(
                [py, "-B", str(wrapper_path)],
                cwd=str(run_cwd),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            import_line = next(
                (ln.split("=", 1)[1].strip() for ln in res.stdout.splitlines() if ln.startswith("__IMPORT_PATH__=")),
                "",
            )
            from_expected_root = bool(import_line) and Path(import_line).resolve().is_relative_to(pythonpath_dir.resolve())
            ok = res.returncode == 0 and from_expected_root
            results.append(
                {
                    "id": eid,
                    "ok": ok,
                    "returncode": res.returncode,
                    "importPath": import_line,
                    "importFromExpectedRoot": from_expected_root,
                    "optionalDep": schema.optionalDep,
                    "stderrTail": res.stderr.strip()[-400:] if res.stderr else "",
                }
            )

    return {
        "ok": all(r["ok"] for r in results) and len(results) > 0,
        "count": len(results),
        "wheel": wheel_info,
        "results": results,
    }


# ---------------------------------------------------------------------------
# Subcommand 4: scaffold (Batch A core + Batch C extension templates)
# ---------------------------------------------------------------------------
TEMPLATE_BATCHES: Dict[str, str] = {
    "minimal": "core",
    "file-manager": "core",
    "scene-3d": "extension",
    "ai-assistant": "extension",
}


def _template_files(template: str, app_name: str, pkg_version: str) -> Dict[str, str]:
    ver_range = _package_version_range(pkg_version)
    common_pyproject = (
        "[project]\n"
        f'name = "{re.sub(r"[^a-zA-Z0-9_-]", "-", app_name).lower().strip("-") or "liber-app"}"\n'
        'version = "0.1.0"\n'
        f'description = "{app_name} (built with PySide6-Fluent-Kit)"\n'
        'requires-python = ">=3.9"\n'
        "dependencies = [\n"
        f'    "PySide6-Fluent-Kit{ver_range}",\n'
        "]\n"
    )

    if template == "minimal":
        main_py = (
            "# coding:utf-8\n"
            "import sys\n"
            "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
            "from fluentkit import BodyLabel, NumberBox, PrimaryPushButton, TitleLabel\n\n\n"
            "class MainWindow(QWidget):\n"
            "    def __init__(self):\n"
            "        super().__init__()\n"
            f"        self.setWindowTitle({app_name!r})\n"
            "        self.resize(520, 320)\n"
            "        lay = QVBoxLayout(self)\n"
            f"        lay.addWidget(TitleLabel({app_name!r}, self))\n"
            '        self.statusLabel = BodyLabel("当前数值：10", self)\n'
            "        lay.addWidget(self.statusLabel)\n"
            "        self.box = NumberBox(self, value=10, minimum=0, maximum=100, step=1)\n"
            '        self.box.valueChanged.connect(lambda v: self.statusLabel.setText(f"当前数值：{v:g}"))\n'
            "        lay.addWidget(self.box)\n"
            '        self.resetBtn = PrimaryPushButton("重置为 10", self)\n'
            "        self.resetBtn.clicked.connect(lambda: self.box.setValue(10))\n"
            "        lay.addWidget(self.resetBtn)\n"
            "        lay.addStretch(1)\n\n\n"
            "def main() -> int:\n"
            "    app = QApplication.instance() or QApplication(sys.argv)\n"
            "    win = MainWindow()\n"
            "    win.show()\n"
            "    try:\n"
            "        return app.exec()\n"
            "    finally:\n"
            "        win.close()\n"
            "        win.deleteLater()\n"
            "        app.processEvents()\n\n\n"
            'if __name__ == "__main__":\n'
            "    raise SystemExit(main())\n"
        )
        req = f"PySide6-Fluent-Kit{ver_range}\n"
        extra_note = "精简安装即可启动，无需 numpy / vispy / QtWebEngine。"

    elif template == "file-manager":
        main_py = (
            "# coding:utf-8\n"
            "import sys\n"
            "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
            "from fluentkit import (\n"
            "    DataColumn,\n"
            "    DataColumnType,\n"
            "    FluentDataGrid,\n"
            "    StatusLevel,\n"
            "    TitleLabel,\n"
            ")\n\n\n"
            "class FileManagerWindow(QWidget):\n"
            "    def __init__(self):\n"
            "        super().__init__()\n"
            f"        self.setWindowTitle({app_name!r})\n"
            "        self.resize(860, 520)\n"
            "        lay = QVBoxLayout(self)\n"
            f"        lay.addWidget(TitleLabel({app_name!r}, self))\n"
            "        columns = [\n"
            '            DataColumn("name", "名称", DataColumnType.TEXT, stretch=True, editable=True),\n'
            '            DataColumn("size_kb", "大小", DataColumnType.NUMBER, width=110, unit="KB", decimals=1),\n'
            '            DataColumn("status", "状态", DataColumnType.STATUS, width=100,\n'
            '                       statusMap={"ready": "已就绪", "syncing": "同步中", "error": "异常"},\n'
            '                       statusLevelMap={"ready": StatusLevel.SUCCESS, "syncing": StatusLevel.INFO, "error": StatusLevel.ERROR}),\n'
            "        ]\n"
            "        records = [\n"
            '            {"id": 1, "name": "config.json", "size_kb": 12.5, "status": "ready"},\n'
            '            {"id": 2, "name": "scene.pcd", "size_kb": 4280.0, "status": "syncing"},\n'
            '            {"id": 3, "name": "runtime.log", "size_kb": 88.0, "status": "error"},\n'
            "        ]\n"
            '        self.grid = FluentDataGrid(columns=columns, records=records, idField="id", checkable=True, editable=True, parent=self)\n'
            "        lay.addWidget(self.grid, 1)\n\n\n"
            "def main() -> int:\n"
            "    app = QApplication.instance() or QApplication(sys.argv)\n"
            "    win = FileManagerWindow()\n"
            "    win.show()\n"
            "    try:\n"
            "        return app.exec()\n"
            "    finally:\n"
            "        win.close()\n"
            "        win.deleteLater()\n"
            "        app.processEvents()\n\n\n"
            'if __name__ == "__main__":\n'
            "    raise SystemExit(main())\n"
        )
        req = f"PySide6-Fluent-Kit{ver_range}\n"
        extra_note = "精简安装即可运行基础表格筛选、勾选与编辑功能。"

    elif template == "scene-3d":
        main_py = (
            "# coding:utf-8\n"
            "import sys\n"
            "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
            "from fluentkit import EmptyState, FluentIcon, TitleLabel\n\n\n"
            "class Scene3DWindow(QWidget):\n"
            "    def __init__(self):\n"
            "        super().__init__()\n"
            f"        self.setWindowTitle({app_name!r})\n"
            "        self.resize(900, 600)\n"
            "        lay = QVBoxLayout(self)\n"
            f"        lay.addWidget(TitleLabel({app_name!r}, self))\n"
            "        try:\n"
            "            from fluentkit.components.vispy import SceneView\n"
            "            self.sceneView = SceneView(self)\n"
            "            lay.addWidget(self.sceneView, 1)\n"
            "        except Exception as exc:\n"
            "            self.sceneView = None\n"
            "            lay.addWidget(EmptyState(\n"
            '                title="三维视图可选依赖未安装",\n'
            '                description=f"请安装 PySide6-Fluent-Kit[full]（当前原因：{exc}）",\n'
            "                icon=FluentIcon.INFO,\n"
            "                parent=self,\n"
            "            ), 1)\n\n"
            "    def closeEvent(self, event):\n"
            "        if self.sceneView is not None:\n"
            '            cleanup = getattr(self.sceneView, "shutdown", None) or getattr(self.sceneView, "cleanup", None)\n'
            "            if callable(cleanup):\n"
            "                cleanup()\n"
            "        super().closeEvent(event)\n\n\n"
            "def main() -> int:\n"
            "    app = QApplication.instance() or QApplication(sys.argv)\n"
            "    win = Scene3DWindow()\n"
            "    win.show()\n"
            "    try:\n"
            "        return app.exec()\n"
            "    finally:\n"
            "        win.close()\n"
            "        win.deleteLater()\n"
            "        app.processEvents()\n\n\n"
            'if __name__ == "__main__":\n'
            "    raise SystemExit(main())\n"
        )
        req = f"PySide6-Fluent-Kit[full]{ver_range}\n"
        extra_note = "完整依赖（vispy / numpy / PyOpenGL）下启用三维场景，精简环境会自动优雅降级。"

    elif template == "ai-assistant":
        main_py = (
            "# coding:utf-8\n"
            "import sys\n"
            "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
            "from fluentkit import (\n"
            "    AssistantMessageRole,\n"
            "    AssistantPanel,\n"
            "    TitleLabel,\n"
            ")\n\n\n"
            "class AIAssistantWindow(QWidget):\n"
            "    def __init__(self):\n"
            "        super().__init__()\n"
            f"        self.setWindowTitle({app_name!r})\n"
            "        self.resize(780, 560)\n"
            "        lay = QVBoxLayout(self)\n"
            f"        lay.addWidget(TitleLabel({app_name!r}, self))\n"
            "        self.panel = AssistantPanel(self)\n"
            "        lay.addWidget(self.panel, 1)\n"
            "        self._seed_offline_demo()\n\n"
            "    def _seed_offline_demo(self):\n"
            "        # 离线演示：不依赖网络或外部模型服务\n"
            '        self.panel.addMessage(AssistantMessageRole.ASSISTANT, "你好！这是离线可回放的 AI 助手示例。")\n\n\n'
            "def main() -> int:\n"
            "    app = QApplication.instance() or QApplication(sys.argv)\n"
            "    win = AIAssistantWindow()\n"
            "    win.show()\n"
            "    try:\n"
            "        return app.exec()\n"
            "    finally:\n"
            "        win.close()\n"
            "        win.deleteLater()\n"
            "        app.processEvents()\n\n\n"
            'if __name__ == "__main__":\n'
            "    raise SystemExit(main())\n"
        )
        req = f"PySide6-Fluent-Kit{ver_range}\n"
        extra_note = "默认纯离线演示，不发起网络请求或启动模型服务。"
    else:
        raise ValueError(f"Unknown template: {template!r} (expected one of {sorted(TEMPLATE_BATCHES)})")

    readme = (
        f"# {app_name}\n\n"
        f"基于 `PySide6-Fluent-Kit` 生成的 `{template}` 项目模板（批次：{TEMPLATE_BATCHES[template]}）。\n\n"
        "## 依赖范围\n\n"
        f"- `PySide6-Fluent-Kit{ver_range}`\n"
        f"- 说明：{extra_note}\n\n"
        "## 运行方式\n\n"
        "```powershell\n"
        "pip install -r requirements.txt\n"
        'python main.py\n'
        "```\n"
    )

    return {
        "main.py": main_py,
        "requirements.txt": req,
        "pyproject.toml": common_pyproject,
        "README.md": readme,
    }


def scaffold_project(
    template: str,
    dest: Path,
    *,
    app_name: Optional[str] = None,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Generate a project template into ``dest``; abort without overwriting on any conflict."""
    if template not in TEMPLATE_BATCHES:
        return {
            "ok": False,
            "template": template,
            "dest": str(dest),
            "conflicts": [],
            "files": [],
            "error": f"Unknown template '{template}', expected one of {sorted(TEMPLATE_BATCHES)}",
        }
    versions = read_static_version(repo_root)
    pkg_version = versions.get("version_py") or versions.get("init_py") or versions.get("setup_py") or "2.0.0"
    name = app_name or f"Liber {template.replace('-', ' ').title()}"
    files = _template_files(template, name, pkg_version)

    conflicts = [rel for rel in sorted(files) if (dest / rel).exists()]
    if conflicts:
        return {
            "ok": False,
            "template": template,
            "dest": str(dest),
            "batch": TEMPLATE_BATCHES[template],
            "conflicts": conflicts,
            "files": [],
            "error": f"目标目录存在 {len(conflicts)} 个冲突文件，已停止且未覆盖现有内容。",
        }

    dest.mkdir(parents=True, exist_ok=True)
    written: List[str] = []
    for rel, content in sorted(files.items()):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        written.append(rel)

    return {
        "ok": True,
        "template": template,
        "dest": str(dest),
        "batch": TEMPLATE_BATCHES[template],
        "versionRange": _package_version_range(pkg_version),
        "conflicts": [],
        "files": written,
    }


# ---------------------------------------------------------------------------
# Subcommand 5: release-dry-run (strictly offline, accepts optional M10 wheel)
# ---------------------------------------------------------------------------
def run_release_dry_run(
    *,
    repo_root: Path = REPO_ROOT,
    wheel_path: Optional[Path] = None,
    expected_version: Optional[str] = None,
    tag: Optional[str] = None,
    output_dir: Optional[Path] = None,
    prev_manifest: Optional[Path] = None,
    verify_wheel_examples: bool = False,
    check_installer: bool = True,
    run_gallery_smoke: bool = False,
    gallery_smoke_items_only: bool = False,
    manifest_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Perform an offline release dry-run producing candidate manifest & rollback checklist."""
    errors: List[str] = []
    warnings: List[str] = []

    versions = read_static_version(repo_root)
    pkg_version = versions.get("version_py") or versions.get("init_py") or versions.get("setup_py") or ""
    if versions.get("setup_py") != versions.get("init_py"):
        errors.append(f"Version mismatch: setup.py={versions.get('setup_py')} != __init__.py={versions.get('init_py')}")
    if versions.get("version_py"):
        for src_key in ("setup_py", "init_py"):
            if versions.get(src_key) != versions["version_py"]:
                errors.append(
                    f"Version mismatch: {src_key}={versions.get(src_key)} != _version.py={versions['version_py']}"
                )
    if expected_version and expected_version != pkg_version:
        errors.append(f"Expected version '{expected_version}' != package version '{pkg_version}'")
    if tag:
        normalized_tag = tag[1:] if tag.startswith("v") else tag
        if normalized_tag != pkg_version:
            errors.append(f"Tag '{tag}' does not align with package version '{pkg_version}'")

    if versions.get("changelog_head") and pkg_version and not pkg_version.startswith(str(versions["changelog_head"])):
        warnings.append(
            f"CHANGELOG.md head ({versions['changelog_head']}) differs from package version ({pkg_version})"
        )

    meta_report = run_validate(repo_root=repo_root, manifest_path=manifest_path)
    if not meta_report["ok"]:
        errors.extend(meta_report["errors"])

    installer_report: Dict[str, Any]
    if check_installer:
        installer_report = inspect_installer_plan(repo_root=repo_root, expected_version=pkg_version or None)
        if installer_report["errors"]:
            errors.extend(installer_report["errors"])
        elif installer_report["status"].startswith("degraded_"):
            warnings.append(
                f"Gallery installer packaging degraded ({installer_report['status']}); --dry-run inspection passed."
            )
    else:
        installer_report = {
            "status": "skipped",
            "built": False,
            "installed": False,
            "note": "Skipped via --skip-installer-check",
        }

    gallery_smoke_report: Dict[str, Any]
    if run_gallery_smoke:
        smoke_out = (output_dir / "gallery-smoke-report.json") if output_dir is not None else None
        gallery_smoke_report = run_gallery_entry_smoke(
            repo_root=repo_root,
            items_only=gallery_smoke_items_only,
            output_report=smoke_out,
        )
        if not gallery_smoke_report["ok"]:
            warnings.append(
                f"gallery_entry offscreen smoke did not fully pass (status={gallery_smoke_report['status']}, "
                f"errors={len(gallery_smoke_report.get('errors') or [])}); see gallerySmoke report."
            )
    else:
        gallery_smoke_report = {
            "status": "not_run",
            "ok": None,
            "ran": False,
            "reason": "opt-in; pass --gallery-smoke to execute offscreen packaging/gallery_entry.py smoke check",
        }

    wheel_report: Optional[Dict[str, Any]] = None
    wheel_examples_report: Optional[Dict[str, Any]] = None
    if wheel_path is not None:
        try:
            with tempfile.TemporaryDirectory(prefix="m17_wheel_verify_") as tmp:
                site_dir = Path(tmp) / "site"
                site_dir.mkdir(parents=True, exist_ok=True)
                wheel_report = _extract_wheel_to_dir(wheel_path, site_dir)
                if wheel_report["version"] and wheel_report["version"] != pkg_version:
                    errors.append(
                        f"Wheel version '{wheel_report['version']}' != package version '{pkg_version}'"
                    )
                if not wheel_report["hasResources"]:
                    errors.append("Wheel is missing fluentkit/_rc resources")
                if not wheel_report["hasChatWeb"]:
                    errors.append("Wheel is missing fluentkit/components/chat_web/web assets")
                # Smoke import strictly from extracted wheel outside repo
                cwd_out = Path(tmp) / "outside"
                cwd_out.mkdir(parents=True, exist_ok=True)
                env = os.environ.copy()
                env["QT_QPA_PLATFORM"] = "offscreen"
                env["PYTHONPATH"] = str(site_dir)
                smoke = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        "import fluentkit, sys; print(fluentkit.__file__); print(fluentkit.__version__)",
                    ],
                    cwd=str(cwd_out),
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=20,
                    check=False,
                )
                lines = [ln.strip() for ln in smoke.stdout.splitlines() if ln.strip()]
                imported_file = lines[0] if lines else ""
                inside_tmp = bool(imported_file) and Path(imported_file).resolve().is_relative_to(site_dir.resolve())
                wheel_report["smokeImportOk"] = smoke.returncode == 0 and inside_tmp
                wheel_report["smokeImportFile"] = imported_file
                if not wheel_report["smokeImportOk"]:
                    errors.append(f"Wheel smoke import failed (returncode={smoke.returncode}, file={imported_file})")
            if verify_wheel_examples and not errors:
                wheel_examples_report = run_examples(example_ids=["number-box"], wheel_path=wheel_path)
                if not wheel_examples_report["ok"]:
                    errors.append("Wheel isolated example execution failed")
        except Exception as exc:
            errors.append(f"Wheel verification failed: {exc}")
    else:
        warnings.append("No candidate --wheel supplied; wheel artifact verification skipped (M10 provides candidate wheel).")

    previous_ref: Optional[Dict[str, Any]] = None
    if prev_manifest is not None and prev_manifest.exists():
        prev_data = json.loads(prev_manifest.read_text(encoding="utf-8"))
        previous_ref = {
            "path": str(prev_manifest),
            "version": prev_data.get("packageVersion"),
            "gitCommit": prev_data.get("gitCommit"),
            "wheelSha256": (prev_data.get("wheel") or {}).get("sha256"),
        }

    ok = len(errors) == 0
    manifest: Dict[str, Any] = {
        "mode": "dry_run",
        "published": False,
        "status": "发布演练通过" if ok else "发布演练失败",
        "packageName": "PySide6-Fluent-Kit",
        "packageVersion": pkg_version,
        "versions": versions,
        "gitCommit": read_git_commit(repo_root),
        "tagPlan": tag or f"v{pkg_version}",
        "metadataValidation": {
            "ok": meta_report["ok"],
            "entryCount": meta_report["entryCount"],
            "navItemCount": meta_report["navItemCount"],
            "functionalTypeCount": meta_report["functionalTypeCount"],
            "originCounts": meta_report["originCounts"],
            "warningCount": len(meta_report.get("warnings") or []),
            "apiDiffSummary": (meta_report.get("apiDiff") or {}).get("summary"),
        },
        "wheel": wheel_report,
        "wheelExamples": wheel_examples_report,
        "installer": installer_report,
        "gallerySmoke": gallery_smoke_report,
        "compatibility": {
            "python": ">=3.9 (verified on 3.11.9)",
            "pyside6": "6.x (verified on 6.12.1)",
            "os": "Windows (primary), Linux offscreen (portable subset)",
            "ltsMatrixDoc": "docs/设计文档/M17长期支持与兼容矩阵.md",
            "optionalDeps": ["scipy", "pillow", "colorthief", "PySide6-Addons", "vispy>=0.9.0", "numpy>=1.20.0", "PyOpenGL>=3.1.0"],
        },
        "untestedBoundaries": [
            "未上传 PyPI，未创建远端 Tag，未在本次任务中部署 GitHub Pages",
            "真实 GPU / Open3D / QtWebEngine / 多屏 DPI / 读屏器 / IME 需原生 Windows 桌面复测",
            "Nuitka 安装程序完整编译与实机安装/卸载未执行（仅执行 --dry-run 命令与版本对齐检查）",
        ],
        "errors": errors,
        "warnings": warnings,
    }

    rollback = {
        "mode": "dry_run",
        "previousSnapshot": previous_ref,
        "policy": [
            "站点保留上一份已验证快照，异常时回滚静态产物而不覆盖历史版本目录。",
            "已分发错误包通过发布新修订版本修正，禁止覆写同版本号产物。",
            "安装说明保留上一已验证版本的可用入口与版本约束。",
        ],
        "currentCandidate": {
            "version": pkg_version,
            "gitCommit": manifest["gitCommit"],
            "wheelSha256": (wheel_report or {}).get("sha256"),
        },
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        _write_json(output_dir / "release-manifest.json", manifest)
        _write_json(output_dir / "rollback-checklist.json", rollback)
        api_diff_sum = (meta_report.get("apiDiff") or {}).get("summary") or {}
        md_lines = [
            f"# 发布演练报告（{manifest['status']}）",
            "",
            f"- 包名：`{manifest['packageName']}`",
            f"- 版本：`{pkg_version}`（Tag 计划：`{manifest['tagPlan']}`）",
            f"- 提交：`{manifest['gitCommit']}`",
            f"- 模式：`dry_run`（已发布：`False`）",
            f"- 元数据校验：`{'通过' if meta_report['ok'] else '失败'}`（{meta_report['entryCount']} 演示 / {meta_report['navItemCount']} 入口 / {meta_report['functionalTypeCount']} 功能类 / {len(meta_report.get('warnings') or [])} 警告）",
            f"- API 差异比对：未豁免差异 {api_diff_sum.get('diffCount', 'N/A')}，已确认项 {api_diff_sum.get('confirmedItemCount', 'N/A')}",
            f"- 安装程序检查：`{installer_report.get('status')}`（Nuitka 已编译：`{installer_report.get('built')}`，版本对齐：`{installer_report.get('versionAligned')}`）",
            f"- Gallery 冒烟入口：`{gallery_smoke_report.get('status')}`（已运行：`{gallery_smoke_report.get('ran')}`）",
            f"- 候选 wheel：`{wheel_report['filename']}` SHA-256 `{wheel_report['sha256']}`" if wheel_report else "- 候选 wheel：未提供（由 M10 构建作业传入）",
            "",
            "## 未验证边界",
            *[f"- {b}" for b in manifest["untestedBoundaries"]],
        ]
        if errors:
            md_lines.extend(["", "## 错误", *[f"- {e}" for e in errors]])
        if warnings:
            md_lines.extend(["", "## 警告", *[f"- {w}" for w in warnings]])
        (output_dir / "RELEASE_DRY_RUN.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8", newline="\n")

    return {"ok": ok, "manifest": manifest, "rollback": rollback}


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="M17 developer tools CLI (offline-first)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Validate versioned metadata, docs linkage, API checks & M12 manifest diff")
    p_val.add_argument("--manifest", type=Path, default=None)
    p_val.add_argument("--output", type=Path, default=None)

    p_map = sub.add_parser("catalog-map", help="Build and validate the unified 294-item runtime catalog mapping")
    p_map.add_argument("--json", action="store_true", help="Emit JSON output (default)")
    p_map.add_argument("--output", type=Path, default=None)
    p_map.add_argument("--manifest", type=Path, default=None)
    p_map.add_argument("--verify-previews", action="store_true", help="Instantiate and verify all 294 previews offscreen")

    p_diff = sub.add_parser("api-diff", help="Compare catalog/dev_metadata exports with M12 public API manifest")
    p_diff.add_argument("--manifest", type=Path, default=DEFAULT_API_MANIFEST_PATH)
    p_diff.add_argument("--format", choices=("json", "markdown"), default="json")
    p_diff.add_argument("--output", type=Path, default=None)

    p_doc = sub.add_parser("docs-check", help="Run docs generation twice in temp copy and check idempotency/links")
    p_doc.add_argument("--output", type=Path, default=None)

    p_ex = sub.add_parser("run-examples", help="Execute generated examples in isolated offscreen subprocesses")
    p_ex.add_argument("--ids", nargs="*", default=None)
    p_ex.add_argument("--python", default=None)
    p_ex.add_argument("--wheel", type=Path, default=None)
    p_ex.add_argument("--output", type=Path, default=None)

    p_sc = sub.add_parser("scaffold", help="Generate runnable project template into target directory")
    p_sc.add_argument("--template", choices=sorted(TEMPLATE_BATCHES), required=True)
    p_sc.add_argument("--dest", type=Path, required=True)
    p_sc.add_argument("--name", default=None)

    p_rel = sub.add_parser("release-dry-run", help="Offline release dry-run & candidate manifest generation")
    p_rel.add_argument("--wheel", type=Path, default=None)
    p_rel.add_argument("--expected-version", default=None)
    p_rel.add_argument("--tag", default=None)
    p_rel.add_argument("--output-dir", type=Path, default=None)
    p_rel.add_argument("--prev-manifest", type=Path, default=None)
    p_rel.add_argument("--verify-wheel-examples", action="store_true")
    p_rel.add_argument("--skip-installer-check", action="store_true")
    p_rel.add_argument("--gallery-smoke", action="store_true")
    p_rel.add_argument("--gallery-smoke-items-only", action="store_true")
    p_rel.add_argument("--manifest", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.cmd == "validate":
        report = run_validate(manifest_path=args.manifest)
        if args.output:
            _write_json(args.output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.cmd == "catalog-map":
        report = run_catalog_map(manifest_path=args.manifest, verify_previews=args.verify_previews)
        if args.output:
            _write_json(args.output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.cmd == "api-diff":
        report = run_api_diff(manifest_path=args.manifest)
        if args.format == "markdown":
            text = format_api_diff_markdown(report)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(text, encoding="utf-8", newline="\n")
            print(text)
        else:
            if args.output:
                _write_json(args.output, report)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.cmd == "docs-check":
        report = run_docs_check()
        if args.output:
            _write_json(args.output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.cmd == "run-examples":
        report = run_examples(example_ids=args.ids, python_exe=args.python, wheel_path=args.wheel)
        if args.output:
            _write_json(args.output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.cmd == "scaffold":
        report = scaffold_project(args.template, args.dest, app_name=args.name)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 2

    if args.cmd == "release-dry-run":
        report = run_release_dry_run(
            wheel_path=args.wheel,
            expected_version=args.expected_version,
            tag=args.tag,
            output_dir=args.output_dir,
            prev_manifest=args.prev_manifest,
            verify_wheel_examples=args.verify_wheel_examples,
            check_installer=not args.skip_installer_check,
            run_gallery_smoke=args.gallery_smoke,
            gallery_smoke_items_only=args.gallery_smoke_items_only,
            manifest_path=args.manifest,
        )
        print(json.dumps(report["manifest"], ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
