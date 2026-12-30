#!/usr/bin/env python3
# coding: utf-8
"""M29 traceable release candidate verification CLI.

Produces a single sanitized JSON manifest tying together:
- exact git commit SHA (and working-tree dirty flag)
- static package version read from ``fluentkit/_version.py``
- wheel (and optional sdist) SHA-256, size, METADATA, py.typed, M27 subpackages & M28 modules
- resource verification via ``scripts/check_resources.py --strict-baseline --wheel <whl>``
- optional clean-checkout link check via ``scripts/check_clean_checkout_links.py``
  (in git-ref mode the build and link check share one resolved commit SHA;
  working-tree mode checks the actual workspace)
- optional isolated venv install -> slim/full smoke -> uninstall verification
- honest per-cell platform matrix (Windows / Ubuntu x 3.9 / 3.11 / 3.12 / 3.13 x slim / full)
- explicit list of unverified external/manual boundaries

All paths emitted in the JSON manifest are sanitized to relative paths or basenames
so no local absolute drive/home paths leak into release artifacts.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE_NAME = "PySide6-Fluent-Kit"
DEFAULT_OUT_DIR = Path("build") / "m29_rc"

MATRIX_PLATFORMS: Tuple[str, ...] = ("Windows", "Ubuntu")
MATRIX_PYTHON_VERSIONS: Tuple[str, ...] = ("3.9", "3.11", "3.12", "3.13")
MATRIX_PROFILES: Tuple[str, ...] = ("slim", "full")

# Active GitHub Actions matrix cells configured in .github/workflows/tests.yml
# and .github/workflows/build-wheel.yml.
CI_CONFIGURED_PYTHON_VERSIONS: Tuple[str, ...] = ("3.11", "3.12")

UNVERIFIED_BOUNDARIES: Tuple[str, ...] = (
    "python_3_9_qt_6_5_minimum_combo",
    "ubuntu_github_actions_remote",
    "macos_native",
    "narrator_nvda_live_audio",
    "physical_keyboard_ime_candidate_window",
    "physical_multi_monitor_mixed_dpi_drag",
    "inno_setup_installer_e2e",
)

M27_SUBPACKAGES: Tuple[str, ...] = (
    "fluentkit/components/widgets/_feedback_progress",
    "fluentkit/components/widgets/_inputs_combos",
    "fluentkit/components/widgets/_feedback_notification",
)

M28_MODULES: Tuple[str, ...] = (
    "fluentkit/components/data_workspace/remote_selector.py",
    "fluentkit/components/data_workspace/async_wizard.py",
)

_WINDOWS_ABS_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/][^\s\"'<>|;,)\]]+")
_POSIX_LOCAL_PATH_RE = re.compile(r"(?<![A-Za-z0-9_.:])/(?:Users|home|root|tmp)/[^\s\"'<>|;,)\]]+")


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_static_version(
    repo_root: Union[Path, str] = REPO_ROOT,
    *,
    git_ref: Optional[str] = None,
) -> str:
    """Read ``__version__`` statically from ``fluentkit/_version.py`` without importing Qt.

    When ``git_ref`` is provided, the file is read strictly from that Git commit
    and never falls back to the working tree.
    """
    rel_path = "fluentkit/_version.py"
    if git_ref is not None:
        ref_text = str(git_ref).strip()
        if not ref_text:
            raise RuntimeError(f"Cannot read {rel_path} at git ref: empty git ref")
        proc = _run_git(["show", f"{ref_text}:{rel_path}"], Path(repo_root))
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip() or "git show failed"
            raise RuntimeError(f"Cannot read {rel_path} at git ref {ref_text!r}: {detail}")
        source = _normalize_newlines(proc.stdout)
        label = f"{ref_text}:{rel_path}"
    else:
        version_file = Path(repo_root) / rel_path
        label = version_file.name
        if not version_file.is_file():
            raise RuntimeError(f"Cannot read __version__ statically from {label}: file not found")
        source = _normalize_newlines(version_file.read_text(encoding="utf-8"))

    try:
        tree = ast.parse(source, filename=label)
    except SyntaxError as exc:
        raise RuntimeError(f"Cannot parse __version__ statically from {label}: {exc}") from exc
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, SyntaxError) as exc:
                        raise RuntimeError(
                            f"Cannot evaluate __version__ statically from {label}: {exc}"
                        ) from exc
                    if isinstance(value, str) and value.strip():
                        return value.strip()
    raise RuntimeError(f"Cannot read __version__ statically from {label}")


def compute_sha256(path: Union[Path, str]) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file."""
    target = Path(path)
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_metadata_headers(meta_text: str) -> Dict[str, Any]:
    """Parse RFC-822-style METADATA header section, ignoring the long-description body."""
    normalized = _normalize_newlines(meta_text)
    header_block = normalized.split("\n\n", 1)[0]
    name: Optional[str] = None
    version: Optional[str] = None
    requires_python: Optional[str] = None
    requires_dist: List[str] = []

    for line in header_block.splitlines():
        if line.startswith("Name:") and name is None:
            name = line.split(":", 1)[1].strip()
        elif line.startswith("Version:") and version is None:
            version = line.split(":", 1)[1].strip()
        elif line.startswith("Requires-Python:") and requires_python is None:
            requires_python = line.split(":", 1)[1].strip()
        elif line.startswith("Requires-Dist:"):
            requires_dist.append(line.split(":", 1)[1].strip())

    return {
        "name": name,
        "version": version,
        "requiresPython": requires_python,
        "requiresDist": requires_dist,
    }


def inspect_wheel_artifact(
    wheel_path: Union[Path, str],
    expected_version: str,
) -> Dict[str, Any]:
    """Inspect a wheel archive and verify version, metadata, py.typed, M27 and M28 layout."""
    path = Path(wheel_path)
    if not path.is_file():
        raise FileNotFoundError(f"Wheel file not found: {path.name}")

    errors: List[str] = []
    meta_headers: Dict[str, Any] = {
        "name": None,
        "version": None,
        "requiresPython": None,
        "requiresDist": [],
    }
    metadata_found = False

    with zipfile.ZipFile(path, "r") as zf:
        infos = list(zf.infolist())
        names = [zi.orig_filename for zi in infos]
        name_set = set(names)
        for zi in infos:
            entry = zi.orig_filename
            if not zi.is_dir() and entry.count("/") == 1 and entry.endswith(".dist-info/METADATA"):
                metadata_found = True
                raw_meta = zf.read(zi).decode("utf-8", errors="replace")
                meta_headers = _parse_metadata_headers(raw_meta)
                break

    if not metadata_found:
        errors.append("missing .dist-info/METADATA entry")

    norm_expected_dist = re.sub(r"[-_.]+", "_", PACKAGE_NAME).lower()
    expected_dist_info = f"{norm_expected_dist}-{expected_version}.dist-info"
    bad_paths: List[str] = []
    duplicate_members: List[str] = []
    seen_raw: set[str] = set()
    seen_trimmed: set[str] = set()
    top_level: set[str] = set()
    dist_info_dirs: set[str] = set()
    for zi in infos:
        raw = zi.orig_filename
        if raw in seen_raw:
            duplicate_members.append(raw)
        seen_raw.add(raw)
        if not raw or "\x00" in raw or "\\" in raw:
            bad_paths.append(raw)
            continue
        if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
            bad_paths.append(raw)
            continue
        is_dir = raw.endswith("/") or zi.is_dir()
        trimmed = raw[:-1] if raw.endswith("/") else raw
        if trimmed in seen_trimmed:
            duplicate_members.append(raw)
        seen_trimmed.add(trimmed)
        parts = trimmed.split("/")
        if any(seg in ("", ".", "..") for seg in parts):
            bad_paths.append(raw)
            continue
        if len(parts) == 1 and not is_dir:
            bad_paths.append(raw)
            top_level.add(parts[0])
            continue
        top = parts[0]
        top_level.add(top)
        if top.endswith(".dist-info"):
            dist_info_dirs.add(top)

    matching_dist_info: set[str] = set()
    for d in dist_info_dirs:
        stem = d[:-len(".dist-info")]
        parts = stem.split("-", 1)
        if len(parts) == 2:
            norm_dir_dist = re.sub(r"[-_.]+", "_", parts[0]).lower()
            if norm_dir_dist == norm_expected_dist and parts[1] == expected_version:
                matching_dist_info.add(d)

    unexpected_top = sorted(top_level - {"fluentkit"} - matching_dist_info)
    if bad_paths:
        errors.append(f"unsafe wheel member paths: {sorted(set(bad_paths))}")
    if duplicate_members:
        errors.append(f"duplicate wheel member entries: {sorted(set(duplicate_members))}")
    if unexpected_top:
        errors.append(f"unexpected top-level wheel entries: {unexpected_top}")
    if len(dist_info_dirs) != 1 or len(matching_dist_info) != 1:
        errors.append(
            f"wheel dist-info mismatch: expected {expected_dist_info!r}, got {sorted(dist_info_dirs)}"
        )
    actual_name = meta_headers["name"]
    norm_actual_name = re.sub(r"[-_.]+", "_", actual_name).lower() if actual_name else None
    name_matches = norm_actual_name == norm_expected_dist
    if not name_matches:
        errors.append(
            f"wheel Name mismatch: expected {PACKAGE_NAME!r}, got {actual_name!r}"
        )

    actual_version = meta_headers["version"]
    version_matches = actual_version == expected_version
    if not version_matches:
        errors.append(
            f"wheel version mismatch: expected {expected_version!r}, got {actual_version!r}"
        )

    py_files = [n for n in names if n.startswith("fluentkit/") and n.endswith(".py")]
    has_py_typed = "fluentkit/py.typed" in name_set
    if not has_py_typed:
        errors.append("missing fluentkit/py.typed")

    m27_status: Dict[str, bool] = {}
    for subpkg in M27_SUBPACKAGES:
        init_path = f"{subpkg}/__init__.py"
        has_subpkg = init_path in name_set
        m27_status[subpkg] = has_subpkg
        if not has_subpkg:
            errors.append(f"missing M27 subpackage: {subpkg}")
    has_m27_subpackages = all(m27_status.values())

    m28_status: Dict[str, bool] = {}
    for mod in M28_MODULES:
        has_mod = mod in name_set
        m28_status[mod] = has_mod
        if not has_mod:
            errors.append(f"missing M28 module: {mod}")
    has_m28_modules = all(m28_status.values())

    has_main_qrc = "fluentkit/_rc/resource.py" in name_set
    has_hybrid_qrc = "fluentkit/hybrid/resource_qml.py" in name_set
    if not has_main_qrc:
        errors.append("missing fluentkit/_rc/resource.py")
    if not has_hybrid_qrc:
        errors.append("missing fluentkit/hybrid/resource_qml.py")

    allowlist_ok = (
        not bad_paths
        and not duplicate_members
        and not unexpected_top
        and len(dist_info_dirs) == 1
        and len(matching_dist_info) == 1
        and name_matches
        and "fluentkit" in top_level
    )
    return {
        "filename": path.name,
        "sizeBytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "metadataName": actual_name,
        "nameMatches": name_matches,
        "version": actual_version,
        "expectedVersion": expected_version,
        "versionMatches": version_matches,
        "requiresPython": meta_headers["requiresPython"],
        "requiresDist": meta_headers["requiresDist"],
        "topLevelEntries": sorted(top_level),
        "unexpectedTopLevel": unexpected_top,
        "distInfoDirs": sorted(dist_info_dirs),
        "expectedDistInfo": expected_dist_info,
        "badMemberPaths": sorted(set(bad_paths)),
        "duplicateMembers": sorted(set(duplicate_members)),
        "allowlistOk": allowlist_ok,
        "pythonFileCount": len(py_files),
        "totalFileCount": len(names),
        "hasPyTyped": has_py_typed,
        "hasMainQrc": has_main_qrc,
        "hasHybridQrc": has_hybrid_qrc,
        "hasM27Subpackages": has_m27_subpackages,
        "m27Subpackages": m27_status,
        "hasM28Modules": has_m28_modules,
        "m28Modules": m28_status,
        "ok": len(errors) == 0,
        "errors": errors,
    }


def inspect_sdist_artifact(sdist_path: Union[Path, str]) -> Dict[str, Any]:
    """Compute traceable metadata for an sdist archive using basename only."""
    path = Path(sdist_path)
    if not path.is_file():
        raise FileNotFoundError(f"Sdist file not found: {path.name}")
    return {
        "filename": path.name,
        "sizeBytes": path.stat().st_size,
        "sha256": compute_sha256(path),
    }


def _normalize_os_name(raw: str) -> Optional[str]:
    low = str(raw or "").strip().lower()
    if low in ("windows", "win32", "windows-latest", "nt"):
        return "Windows"
    if low in ("ubuntu", "linux", "ubuntu-latest"):
        return "Ubuntu"
    return None


def _normalize_python_minor(raw: str) -> Optional[str]:
    m = re.match(r"^\s*(\d+\.\d+)(?:\.\d+)?", str(raw or ""))
    return m.group(1) if m else None


def _normalize_local_results(
    local_results: Optional[Union[Mapping[Any, Any], Sequence[Mapping[str, Any]]]],
) -> Dict[Tuple[str, str, str], Dict[str, Any]]:
    normalized: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    if not local_results:
        return normalized

    def _coerce_entry(value: Any) -> Dict[str, Any]:
        if isinstance(value, str):
            return {"status": value.strip().lower()}
        if isinstance(value, bool):
            return {"status": "passed" if value else "failed"}
        if isinstance(value, Mapping):
            entry = dict(value)
            if "status" not in entry and "ok" in entry:
                entry["status"] = "passed" if bool(entry["ok"]) else "failed"
            return entry
        return {"status": "untested"}

    if isinstance(local_results, Mapping):
        for key, value in local_results.items():
            os_raw: Optional[str] = None
            py_raw: Optional[str] = None
            profile_raw: Optional[str] = None
            if isinstance(key, tuple) and len(key) == 3:
                os_raw, py_raw, profile_raw = str(key[0]), str(key[1]), str(key[2])
            elif isinstance(key, str):
                parts = re.split(r"[:|/]", key.strip())
                if len(parts) == 3:
                    os_raw, py_raw, profile_raw = parts[0], parts[1], parts[2]
            if os_raw is None or py_raw is None or profile_raw is None:
                continue
            os_norm = _normalize_os_name(os_raw)
            py_norm = _normalize_python_minor(py_raw)
            prof_norm = profile_raw.strip().lower()
            if os_norm and py_norm and prof_norm in MATRIX_PROFILES:
                normalized[(os_norm, py_norm, prof_norm)] = _coerce_entry(value)
    else:
        for item in local_results:
            if not isinstance(item, Mapping):
                continue
            os_norm = _normalize_os_name(str(item.get("os") or item.get("platform") or ""))
            py_norm = _normalize_python_minor(str(item.get("pythonVersion") or item.get("python") or ""))
            prof_norm = str(item.get("profile") or "").strip().lower()
            if os_norm and py_norm and prof_norm in MATRIX_PROFILES:
                normalized[(os_norm, py_norm, prof_norm)] = _coerce_entry(item)

    return normalized


def build_platform_matrix_template(
    local_results: Optional[Union[Mapping[Any, Any], Sequence[Mapping[str, Any]]]] = None,
) -> List[Dict[str, Any]]:
    """Build an honest per-cell OS x Python x profile verification matrix.

    Only cells with an exact matching runtime entry in ``local_results`` may be
    marked ``"passed"`` or ``"failed"``. No result is ever borrowed from another
    OS, Python minor version, or dependency profile.
    """
    evidence_map = _normalize_local_results(local_results)
    rows: List[Dict[str, Any]] = []

    for os_name in MATRIX_PLATFORMS:
        for py_ver in MATRIX_PYTHON_VERSIONS:
            ci_configured = py_ver in CI_CONFIGURED_PYTHON_VERSIONS
            for profile in MATRIX_PROFILES:
                key = (os_name, py_ver, profile)
                entry = evidence_map.get(key)
                if entry is not None:
                    raw_status = str(entry.get("status") or "untested").strip().lower()
                    if raw_status not in ("passed", "failed", "untested", "ci_configured_pending"):
                        raw_status = "untested"
                    status = raw_status
                    source = str(entry.get("source") or "local_runtime")
                    details = {
                        k: v
                        for k, v in entry.items()
                        if k not in ("os", "platform", "python", "pythonVersion", "profile", "status", "source")
                    }
                else:
                    status = "ci_configured_pending" if ci_configured else "untested"
                    source = "ci_workflow_config" if ci_configured else "none"
                    details = {}

                row: Dict[str, Any] = {
                    "os": os_name,
                    "pythonVersion": py_ver,
                    "profile": profile,
                    "status": status,
                    "ciConfigured": ci_configured,
                    "source": source,
                }
                if details:
                    row["evidence"] = details
                rows.append(row)

    return rows


def _basename_from_raw_path(raw: str) -> str:
    stripped = raw.replace("\\", "/").rstrip("/")
    if not stripped:
        return "<local-path>"
    return stripped.rsplit("/", 1)[-1] or "<local-path>"


def sanitize_string(text: str, repo_root: Optional[Path] = None) -> str:
    """Scrub local absolute drive/home paths from a string value."""
    result = text
    if repo_root is not None:
        resolved = repo_root.resolve()
        for prefix in (str(resolved), resolved.as_posix()):
            if not prefix:
                continue
            if result == prefix:
                return "."
            for sep in ("/", "\\"):
                if result.startswith(prefix + sep):
                    rel = result[len(prefix) + 1 :].replace("\\", "/")
                    return rel
            result = result.replace(prefix + "\\", "").replace(prefix + "/", "").replace(prefix, ".")

    home = Path.home()
    for prefix in (str(home), home.as_posix()):
        if not prefix:
            continue
        if result == prefix:
            return "<home>"
        result = result.replace(prefix + "\\", "<home>/").replace(prefix + "/", "<home>/").replace(prefix, "<home>")

    result = _WINDOWS_ABS_PATH_RE.sub(
        lambda m: f"<local-path>/{_basename_from_raw_path(m.group(0))}",
        result,
    )
    result = _POSIX_LOCAL_PATH_RE.sub(
        lambda m: f"<local-path>/{_basename_from_raw_path(m.group(0))}",
        result,
    )
    return result


def sanitize_value(value: Any, repo_root: Optional[Path] = None) -> Any:
    """Recursively sanitize paths in JSON-compatible structures."""
    if isinstance(value, Path):
        return sanitize_string(str(value), repo_root=repo_root)
    if isinstance(value, str):
        return sanitize_string(value, repo_root=repo_root)
    if isinstance(value, list):
        return [sanitize_value(item, repo_root=repo_root) for item in value]
    if isinstance(value, tuple):
        return [sanitize_value(item, repo_root=repo_root) for item in value]
    if isinstance(value, dict):
        return {
            sanitize_string(str(k), repo_root=repo_root): sanitize_value(v, repo_root=repo_root)
            for k, v in value.items()
        }
    return value


def _run_git(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


def _collect_git_metadata(repo_root: Path, git_ref: str, working_tree: bool) -> Dict[str, Any]:
    ref_to_resolve = "HEAD" if working_tree else git_ref
    rev_proc = _run_git(["rev-parse", "--verify", f"{ref_to_resolve}^{{commit}}"], repo_root)
    commit_sha = rev_proc.stdout.strip() if rev_proc.returncode == 0 else ""
    if not working_tree and not commit_sha:
        raise RuntimeError(f"Cannot resolve git ref {git_ref!r} to a commit SHA")
    branch_proc = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_root)
    branch = branch_proc.stdout.strip() if branch_proc.returncode == 0 else ""
    status_proc = _run_git(["status", "--porcelain"], repo_root)
    dirty = bool(status_proc.stdout.strip()) if status_proc.returncode == 0 else False
    return {
        "commitSha": commit_sha,
        "shortCommit": commit_sha[:7] if commit_sha else "",
        "branch": branch,
        "requestedRef": "working-tree" if working_tree else git_ref,
        "sourceMode": "working-tree" if working_tree else "git-ref",
        "workingTreeDirty": dirty,
    }


def _build_wheel_via_script(
    repo_root: Path,
    out_dir: Path,
    *,
    git_ref: str,
    working_tree: bool,
    no_isolation: bool,
) -> Path:
    build_script = repo_root / "scripts" / "build_and_verify_wheel.py"
    if not build_script.is_file():
        raise FileNotFoundError("scripts/build_and_verify_wheel.py not found")
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-B", str(build_script), "--out-dir", str(out_dir)]
    if working_tree:
        cmd.extend(["--no-isolation"] if no_isolation else [])
    else:
        cmd.extend(["--from-git", "--git-ref", git_ref])
        if no_isolation:
            cmd.append("--no-isolation")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Wheel build failed (rc={proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()[-800:]}"
        )
    wheels = sorted(out_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise RuntimeError(f"Expected 1 built wheel, found {len(wheels)}: {[w.name for w in wheels]}")
    return wheels[0]


def _run_resource_verification(repo_root: Path, wheel_path: Path) -> Dict[str, Any]:
    script = repo_root / "scripts" / "check_resources.py"
    if not script.is_file():
        return {"status": "failed", "ok": False, "error": "scripts/check_resources.py not found"}
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(repo_root)
    proc = subprocess.run(
        [sys.executable, "-B", str(script), "--strict-baseline", "--wheel", str(wheel_path)],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )
    ok = proc.returncode == 0
    return {
        "status": "passed" if ok else "failed",
        "ok": ok,
        "returncode": proc.returncode,
        "stdoutTail": (proc.stdout or "").strip()[-800:],
        "stderrTail": (proc.stderr or "").strip()[-400:],
    }


def _run_link_verification(repo_root: Path, *, git_ref: Optional[str] = None) -> Dict[str, Any]:
    script = repo_root / "scripts" / "check_clean_checkout_links.py"
    if not script.is_file():
        return {
            "status": "skipped_missing_script",
            "ok": None,
            "reason": "scripts/check_clean_checkout_links.py not present",
            "sourceMode": "git-ref" if git_ref else "working-tree",
        }
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-B", str(script)]
    if git_ref:
        cmd.extend(["--git-ref", git_ref])
    proc = subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    ok = proc.returncode == 0
    report: Dict[str, Any] = {
        "status": "passed" if ok else "failed",
        "ok": ok,
        "returncode": proc.returncode,
        "sourceMode": "git-ref" if git_ref else "working-tree",
        "stdoutTail": (proc.stdout or "").strip()[-800:],
        "stderrTail": (proc.stderr or "").strip()[-400:],
    }
    if git_ref:
        report["gitRef"] = git_ref
    return report


def _run_venv_verification(
    repo_root: Path,
    wheel_path: Path,
    python_exe: Path,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    script = repo_root / "scripts" / "build_and_verify_wheel.py"
    if not script.is_file():
        return {"ok": False, "error": "scripts/build_and_verify_wheel.py not found"}, []

    with tempfile.TemporaryDirectory(prefix="m29_venv_report_") as tmp:
        report_path = Path(tmp) / "verify_report.json"
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [
                str(python_exe),
                "-B",
                str(script),
                "--verify-wheel",
                str(wheel_path),
                "--verify-envs",
                "slim,full",
                "--report",
                str(report_path),
            ],
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
            check=False,
        )
        payload: Dict[str, Any] = {}
        if report_path.is_file():
            try:
                payload = json.loads(report_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {}

    host_os = _normalize_os_name(platform.system()) or platform.system()
    verifications = payload.get("verifications") if isinstance(payload.get("verifications"), dict) else {}
    profiles_summary: Dict[str, Any] = {}
    matrix_entries: List[Dict[str, Any]] = []

    for profile_name in MATRIX_PROFILES:
        prof = verifications.get(profile_name)
        if not isinstance(prof, dict):
            continue
        py_ver = str(prof.get("python_version") or "")
        prof_ok = bool(prof.get("ok"))
        summary = {
            "ok": prof_ok,
            "pythonVersion": py_ver,
            "pyside6Version": prof.get("pyside6_version"),
            "framelessVersion": prof.get("frameless_version"),
            "darkdetectVersion": prof.get("darkdetect_version"),
            "uninstallChecked": prof.get("uninstall_checked"),
            "uninstallOk": prof.get("uninstall_ok"),
        }
        profiles_summary[profile_name] = summary
        if py_ver:
            matrix_entries.append(
                {
                    "os": host_os,
                    "pythonVersion": py_ver,
                    "profile": profile_name,
                    "status": "passed" if prof_ok else "failed",
                    "source": "isolated_venv_verify",
                    "pyside6Version": prof.get("pyside6_version"),
                    "uninstallOk": prof.get("uninstall_ok"),
                }
            )

    run_ok = proc.returncode == 0 and bool(payload.get("ok"))
    return {
        "os": host_os,
        "pythonExecutable": python_exe.name,
        "ok": run_ok,
        "returncode": proc.returncode,
        "profiles": profiles_summary,
    }, matrix_entries


def build_release_candidate_manifest(
    *,
    repo_root: Path = REPO_ROOT,
    git_ref: str = "HEAD",
    working_tree: bool = False,
    out_dir: Path = DEFAULT_OUT_DIR,
    wheel_path: Optional[Path] = None,
    sdist_path: Optional[Path] = None,
    verify_resources: bool = True,
    verify_links: Optional[bool] = None,
    verify_venv_pythons: Optional[Sequence[Path]] = None,
    no_isolation: bool = True,
    local_results: Optional[Union[Mapping[Any, Any], Sequence[Mapping[str, Any]]]] = None,
) -> Dict[str, Any]:
    """Run RC checks and return a sanitized traceable manifest dictionary."""
    resolved_root = repo_root.resolve()
    resolved_out = out_dir if out_dir.is_absolute() else (resolved_root / out_dir)
    git_meta = _collect_git_metadata(resolved_root, git_ref=git_ref, working_tree=working_tree)
    pinned_commit = "" if working_tree else str(git_meta["commitSha"])
    if working_tree:
        expected_version = read_static_version(resolved_root)
    else:
        expected_version = read_static_version(resolved_root, git_ref=pinned_commit)

    if wheel_path is not None:
        selected_wheel = wheel_path if wheel_path.is_absolute() else (resolved_root / wheel_path)
    else:
        selected_wheel = _build_wheel_via_script(
            resolved_root,
            resolved_out,
            git_ref=pinned_commit or git_ref,
            working_tree=working_tree,
            no_isolation=no_isolation,
        )

    wheel_info = inspect_wheel_artifact(selected_wheel, expected_version=expected_version)

    sdist_info: Optional[Dict[str, Any]] = None
    if sdist_path is not None:
        selected_sdist = sdist_path if sdist_path.is_absolute() else (resolved_root / sdist_path)
        sdist_info = inspect_sdist_artifact(selected_sdist)
    else:
        candidate_sdists = sorted(selected_wheel.parent.glob("*.tar.gz"))
        if candidate_sdists:
            sdist_info = inspect_sdist_artifact(candidate_sdists[0])

    if verify_resources:
        resource_report = _run_resource_verification(resolved_root, selected_wheel)
    else:
        resource_report = {"status": "skipped", "ok": None}

    should_verify_links = (
        verify_links
        if verify_links is not None
        else (resolved_root / "scripts" / "check_clean_checkout_links.py").is_file()
    )
    if should_verify_links:
        link_report = _run_link_verification(
            resolved_root,
            git_ref=pinned_commit or None,
        )
    else:
        link_report = {"status": "skipped", "ok": None}

    venv_reports: List[Dict[str, Any]] = []
    collected_results: List[Dict[str, Any]] = []
    if local_results:
        if isinstance(local_results, Mapping):
            for k, v in local_results.items():
                if isinstance(k, tuple) and len(k) == 3:
                    entry = dict(v) if isinstance(v, Mapping) else {"status": str(v)}
                    entry.update({"os": k[0], "pythonVersion": k[1], "profile": k[2]})
                    collected_results.append(entry)
        else:
            for item in local_results:
                if isinstance(item, Mapping):
                    collected_results.append(dict(item))

    for py_exe in verify_venv_pythons or ():
        v_report, v_entries = _run_venv_verification(resolved_root, selected_wheel, Path(py_exe))
        venv_reports.append(v_report)
        collected_results.extend(v_entries)

    matrix = build_platform_matrix_template(collected_results or None)

    checks_ok = bool(wheel_info["ok"])
    if resource_report["ok"] is False:
        checks_ok = False
    if link_report["ok"] is False:
        checks_ok = False
    if any(not r["ok"] for r in venv_reports):
        checks_ok = False

    manifest: Dict[str, Any] = {
        "schemaVersion": 1,
        "packageName": PACKAGE_NAME,
        "packageVersion": expected_version,
        "git": git_meta,
        "wheel": wheel_info,
        "sdist": sdist_info,
        "resourceVerification": resource_report,
        "linkVerification": link_report,
        "venvVerifications": venv_reports,
        "platformMatrix": matrix,
        "unverifiedBoundaries": list(UNVERIFIED_BOUNDARIES),
        "ok": checks_ok,
    }
    return sanitize_value(manifest, repo_root=resolved_root)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify an M29 release candidate and emit a sanitized traceable JSON manifest."
    )
    parser.add_argument("--git-ref", default="HEAD", help="Git ref to build from (default: HEAD).")
    parser.add_argument(
        "--working-tree",
        action="store_true",
        help="Build from the current working tree (pre-commit RC dry-run).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for built wheel/artifacts (default: build/m29_rc).",
    )
    parser.add_argument(
        "--wheel",
        type=Path,
        default=None,
        help="Inspect an existing wheel instead of rebuilding.",
    )
    parser.add_argument(
        "--sdist",
        type=Path,
        default=None,
        help="Optional existing sdist (.tar.gz) to record SHA-256 metadata for.",
    )
    res_group = parser.add_mutually_exclusive_group()
    res_group.add_argument(
        "--verify-resources",
        dest="verify_resources",
        action="store_true",
        default=True,
        help="Run scripts/check_resources.py --strict-baseline --wheel <whl> (default: True).",
    )
    res_group.add_argument(
        "--no-verify-resources",
        dest="verify_resources",
        action="store_false",
        help="Skip resource verification.",
    )
    link_group = parser.add_mutually_exclusive_group()
    link_group.add_argument(
        "--verify-links",
        dest="verify_links",
        action="store_true",
        default=None,
        help="Run scripts/check_clean_checkout_links.py (default: auto if script exists).",
    )
    link_group.add_argument(
        "--no-verify-links",
        dest="verify_links",
        action="store_false",
        help="Skip clean-checkout link verification.",
    )
    parser.add_argument(
        "--verify-venv-python",
        action="append",
        type=Path,
        default=[],
        help="Python executable for clean venv slim/full install-smoke-uninstall verification (repeatable).",
    )
    parser.add_argument(
        "--use-isolation",
        action="store_true",
        help="Build wheel with pip build isolation instead of --no-isolation.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write sanitized JSON manifest to this path.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    manifest = build_release_candidate_manifest(
        repo_root=REPO_ROOT,
        git_ref=args.git_ref,
        working_tree=args.working_tree,
        out_dir=args.out_dir,
        wheel_path=args.wheel,
        sdist_path=args.sdist,
        verify_resources=args.verify_resources,
        verify_links=args.verify_links,
        verify_venv_pythons=args.verify_venv_python,
        no_isolation=not args.use_isolation,
    )
    serialized = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(serialized)
    sys.stdout.write(serialized)
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
