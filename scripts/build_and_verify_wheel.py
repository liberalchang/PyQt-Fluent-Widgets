#!/usr/bin/env python3
# coding: utf-8
"""M10.3 干净 wheel 构建、溯源清单与双环境（精简 / full）验证脚本。

典型用法：
1. 仅构建并输出溯源清单：
   python -B scripts/build_and_verify_wheel.py --out-dir <empty_dir> --from-git
2. 构建并验证双虚拟环境：
   python -B scripts/build_and_verify_wheel.py --out-dir <empty_dir> --verify-envs slim,full
3. 在 CI 或本地独立验证既有 wheel（不重新构建）：
   python -B scripts/build_and_verify_wheel.py --verify-wheel <wheel_path> --verify-envs slim,full --report <json_path>
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE_NAME = "PySide6-Fluent-Kit"
VERSION_FILE = REPO_ROOT / "fluentkit" / "_version.py"
CHANGELOG_FILE = REPO_ROOT / "CHANGELOG.md"

REMOVED_LEGACY_FILES = (
    "fluentkit/_rc/resource.qrc.backup",
    "fluentkit/_rc/resource.qrc.backup2",
    "fluentkit/components/vispy/drawing/backup/data_models.py.bak",
    "fluentkit/components/vispy/drawing/backup/drawing_canvas.py.bak",
    "fluentkit/components/vispy/drawing/backup/interaction_manager.py.bak",
    "fluentkit/untitled.ui",
)


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_static_version(version_file: Path = VERSION_FILE) -> str:
    """静态解析 fluentkit/_version.py 中的 __version__，不导入 Qt。"""
    source = _normalize_newlines(version_file.read_text(encoding="utf-8"))
    tree = ast.parse(source, filename=str(version_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
    raise RuntimeError(f"无法从 {version_file} 静态读取 __version__")


def check_changelog_version(version: str, changelog_file: Path = CHANGELOG_FILE) -> bool:
    """检查 CHANGELOG.md 是否存在对应版本标题（兼容 CRLF/LF）。"""
    if not changelog_file.is_file():
        return False
    text = _normalize_newlines(changelog_file.read_text(encoding="utf-8"))
    pattern = re.compile(rf"^#+\s+v?{re.escape(version)}(?:\b|\s|$)", re.MULTILINE)
    return bool(pattern.search(text))


def _run_git(args: list[str], cwd: Path | None = None) -> str:
    work_dir = REPO_ROOT if cwd is None else cwd
    proc = subprocess.run(
        ["git", *args],
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _resolve_git_commit(ref: str, cwd: Path | None = None) -> str:
    """将 git 引用解析并固定为完整的 commit SHA。"""
    sha = _run_git(["rev-parse", "--verify", f"{ref}^{{commit}}"], cwd)
    if not sha or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError(f"无法将 git ref {ref!r} 解析为完整 commit SHA")
    return sha


def _list_source_python_files(src_root: Path) -> set[str]:
    """列出源码树中 fluentkit/ 下的全部 Python 文件相对路径（POSIX）。"""
    pkg_root = src_root / "fluentkit"
    if not pkg_root.is_dir():
        return set()
    return {
        p.relative_to(src_root).as_posix()
        for p in pkg_root.rglob("*.py")
        if p.is_file()
    }


def _list_git_python_files(commit_sha: str, cwd: Path | None = None) -> set[str]:
    """从固定 git commit 读取 fluentkit/ 下的全部 Python 文件集合。"""
    work_dir = REPO_ROOT if cwd is None else cwd
    proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", commit_sha, "--", "fluentkit"],
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git ls-tree 失败: {proc.stderr.strip()}")
    return {
        line.strip().replace("\\", "/")
        for line in proc.stdout.splitlines()
        if line.strip().endswith(".py")
    }


def get_git_info(cwd: Path | None = None, pinned_commit: str | None = None, requested_ref: str | None = None) -> dict[str, Any]:
    work_dir = REPO_ROOT if cwd is None else cwd
    commit = pinned_commit or _run_git(["rev-parse", "HEAD"], work_dir)
    short_commit = commit[:7] if commit else ""
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], work_dir)
    status = _run_git(["status", "--porcelain"], work_dir)
    info: dict[str, Any] = {
        "commit": commit,
        "short_commit": short_commit,
        "branch": branch,
        "dirty": False if pinned_commit else bool(status),
        "working_tree_dirty": bool(status),
    }
    if requested_ref is not None:
        info["requested_ref"] = requested_ref
    return info


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _audit_wheel_identity(
    infos: list[zipfile.ZipInfo],
    metadata_name: str | None,
    metadata_version: str | None,
    expected_version: str | None,
) -> dict[str, Any]:
    """Strictly validate all wheel member orig_filename paths, duplicates, top-level allowlist, and dist-info identity."""
    norm_expected_dist = re.sub(r"[-_.]+", "_", PACKAGE_NAME).lower()
    bad_paths: list[str] = []
    duplicate_members: list[str] = []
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

    ver_for_dist = expected_version or metadata_version
    expected_dist_info = f"{norm_expected_dist}-{ver_for_dist}.dist-info" if ver_for_dist else None
    matching_dist_info = set()
    if ver_for_dist:
        for d in dist_info_dirs:
            stem = d[:-len(".dist-info")]
            parts = stem.split("-", 1)
            if len(parts) == 2:
                norm_dir_dist = re.sub(r"[-_.]+", "_", parts[0]).lower()
                if norm_dir_dist == norm_expected_dist and parts[1] == ver_for_dist:
                    matching_dist_info.add(d)
    allowed_top = {"fluentkit"} | matching_dist_info
    unexpected_top = sorted(top_level - allowed_top)
    norm_meta_name = re.sub(r"[-_.]+", "_", metadata_name).lower() if metadata_name else None
    name_ok = norm_meta_name == norm_expected_dist
    dist_info_ok = (
        len(dist_info_dirs) == 1
        and len(matching_dist_info) == 1
        and name_ok
    )
    return {
        "top_level_entries": sorted(top_level),
        "unexpected_top_level": unexpected_top,
        "dist_info_dirs": sorted(dist_info_dirs),
        "expected_dist_info": expected_dist_info,
        "bad_member_paths": sorted(set(bad_paths)),
        "duplicate_members": sorted(set(duplicate_members)),
        "metadata_name": metadata_name,
        "name_matches": name_ok,
        "dist_info_ok": dist_info_ok,
        "allowlist_ok": (
            not unexpected_top
            and not bad_paths
            and not duplicate_members
            and dist_info_ok
            and "fluentkit" in top_level
        ),
    }


def inspect_wheel(
    wheel_path: Path,
    expected_version: str | None = None,
    expected_python_files: set[str] | None = None,
    expected_sha256: str | None = None,
    expected_requires_python: str | None = None,
) -> dict[str, Any]:
    """检查 wheel 归档内容、元数据版本、顶层白名单、dist-info 身份、Python 文件集合与资源文件。"""
    with zipfile.ZipFile(wheel_path, "r") as zf:
        infos = list(zf.infolist())
        names = [zi.orig_filename for zi in infos]
        name_set = set(names)
        metadata_name = None
        metadata_version = None
        requires_python = None
        requires_dist: list[str] = []
        for zi in infos:
            raw = zi.orig_filename
            if not zi.is_dir() and raw.count("/") == 1 and raw.endswith(".dist-info/METADATA"):
                meta_text = _normalize_newlines(zf.read(zi).decode("utf-8", errors="replace"))
                header_text = meta_text.split("\n\n", 1)[0]
                mn = re.search(r"^Name:\s*(.+)$", header_text, re.MULTILINE)
                if mn:
                    metadata_name = mn.group(1).strip()
                m = re.search(r"^Version:\s*(.+)$", header_text, re.MULTILINE)
                if m:
                    metadata_version = m.group(1).strip()
                rp = re.search(r"^Requires-Python:\s*(.+)$", header_text, re.MULTILINE)
                if rp:
                    requires_python = rp.group(1).strip()
                requires_dist = [
                    line.split(":", 1)[1].strip()
                    for line in header_text.splitlines()
                    if line.startswith("Requires-Dist:")
                ]
                break

    identity = _audit_wheel_identity(infos, metadata_name, metadata_version, expected_version)

    py_files = sorted(n for n in names if n.startswith("fluentkit/") and n.endswith(".py"))
    py_file_set = set(py_files)
    chat_web_files = [
        n for n in names
        if n.startswith("fluentkit/components/chat_web/web/") and not n.endswith("/")
    ]
    legacy_present = [f for f in REMOVED_LEGACY_FILES if f in name_set]

    missing_py_files: list[str] = []
    extra_py_files: list[str] = []
    py_set_checked = expected_python_files is not None
    if expected_python_files is not None:
        missing_py_files = sorted(expected_python_files - py_file_set)
        extra_py_files = sorted(py_file_set - expected_python_files)

    sha256 = _sha256_file(wheel_path)
    sha256_ok = (expected_sha256 is None) or (sha256 == expected_sha256)
    version_ok = (expected_version is None) or (metadata_version == expected_version)
    requires_python_ok = (expected_requires_python is None) or (requires_python == expected_requires_python)
    py_set_ok = (not py_set_checked) or (not missing_py_files and not extra_py_files)
    return {
        "wheel_filename": wheel_path.name,
        "wheel_size_bytes": wheel_path.stat().st_size,
        "wheel_sha256": sha256,
        "sha256_matches": sha256_ok,
        "metadata_name": metadata_name,
        "name_matches": identity["name_matches"],
        "metadata_version": metadata_version,
        "version_matches": version_ok,
        "requires_python": requires_python,
        "requires_python_matches": requires_python_ok,
        "requires_dist": requires_dist,
        "total_entries": len(names),
        "top_level_entries": identity["top_level_entries"],
        "unexpected_top_level": identity["unexpected_top_level"],
        "dist_info_dirs": identity["dist_info_dirs"],
        "expected_dist_info": identity["expected_dist_info"],
        "dist_info_ok": identity["dist_info_ok"],
        "bad_member_paths": identity["bad_member_paths"],
        "duplicate_members": identity["duplicate_members"],
        "allowlist_ok": identity["allowlist_ok"],
        "python_files_count": len(py_files),
        "expected_python_files_count": len(expected_python_files) if expected_python_files is not None else None,
        "python_files_set_checked": py_set_checked,
        "python_files_set_matches": py_set_ok,
        "missing_python_files": missing_py_files,
        "extra_python_files": extra_py_files,
        "python_files": py_files,
        "chat_web_files_count": len(chat_web_files),
        "has_py_typed": "fluentkit/py.typed" in name_set,
        "has_version_module": "fluentkit/_version.py" in name_set,
        "has_main_qrc": "fluentkit/_rc/resource.py" in name_set,
        "has_hybrid_qrc": "fluentkit/hybrid/resource_qml.py" in name_set,
        "forbidden_legacy_files_present": legacy_present,
        "ok": (
            version_ok
            and requires_python_ok
            and sha256_ok
            and py_set_ok
            and identity["allowlist_ok"]
            and "fluentkit/py.typed" in name_set
            and "fluentkit/_version.py" in name_set
            and "fluentkit/_rc/resource.py" in name_set
            and "fluentkit/hybrid/resource_qml.py" in name_set
            and len(chat_web_files) >= 31
            and not legacy_present
        ),
    }


def _export_git_archive(dest_dir: Path, pinned_commit: str) -> Path:
    """将固定 git commit 导出到干净目录，避免混入未跟踪文件或历史产物。"""
    archive_path = dest_dir / "source.tar"
    proc = subprocess.run(
        ["git", "archive", "--format=tar", "-o", str(archive_path), pinned_commit],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git archive 失败: {proc.stderr.strip()}")
    src_dir = dest_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    shutil.unpack_archive(str(archive_path), str(src_dir))
    archive_path.unlink()
    return src_dir


def build_wheel(
    out_dir: Path,
    from_git: bool = False,
    git_ref: str = "HEAD",
    no_isolation: bool = False,
    check_clean: bool = False,
    check_changelog: bool = False,
) -> tuple[Path, dict[str, Any]]:
    """在空输出目录构建单份 wheel 并生成溯源清单。"""
    pinned_commit = _resolve_git_commit(git_ref) if from_git else None
    git_info = get_git_info(pinned_commit=pinned_commit, requested_ref=git_ref if from_git else None)
    if check_clean and git_info["working_tree_dirty"]:
        raise RuntimeError("工作区存在未提交改动，无法通过 --check-clean 检查")

    out_dir.mkdir(parents=True, exist_ok=True)
    existing_wheels = list(out_dir.glob("*.whl"))
    if existing_wheels:
        raise RuntimeError(f"输出目录非空（已有 wheel）: {[w.name for w in existing_wheels]}")

    with tempfile.TemporaryDirectory(prefix="qfw_build_src_") as tmp:
        tmp_path = Path(tmp)
        build_src = _export_git_archive(tmp_path, pinned_commit) if (from_git and pinned_commit) else REPO_ROOT

        # 从实际待构建源码目录读取版本与 CHANGELOG，并采集精确 Python 文件集合
        expected_version = read_static_version(build_src / "fluentkit" / "_version.py")
        changelog_ok = check_changelog_version(expected_version, build_src / "CHANGELOG.md")
        if check_changelog and not changelog_ok:
            raise RuntimeError(f"待构建源码 CHANGELOG.md 中未找到版本 {expected_version} 的条目")
        expected_py_files = _list_source_python_files(build_src)

        cmd = [sys.executable, "-B", "-m", "build", "--wheel", "--outdir", str(out_dir)]
        if no_isolation:
            cmd.append("--no-isolation")

        proc = subprocess.run(
            cmd,
            cwd=str(build_src),
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"wheel 构建失败 (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

    wheels = sorted(out_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise RuntimeError(f"预期生成 1 个 wheel，实际得到: {[w.name for w in wheels]}")

    wheel_path = wheels[0]
    inspection = inspect_wheel(
        wheel_path,
        expected_version=expected_version,
        expected_python_files=expected_py_files,
    )
    provenance = {
        "package_name": PACKAGE_NAME,
        "version": expected_version,
        "changelog_has_version": changelog_ok,
        "built_from_git_archive": from_git,
        "git_ref": pinned_commit if (from_git and pinned_commit) else "working-tree",
        "requested_git_ref": git_ref if from_git else "working-tree",
        "git": git_info,
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "build_tools": {
            "build": _pkg_version("build"),
            "setuptools": _pkg_version("setuptools"),
            "wheel": _pkg_version("wheel"),
        },
        "no_isolation": no_isolation,
        "inspection": inspection,
    }
    provenance_path = out_dir / "wheel_provenance.json"
    provenance_path.write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8")
    return wheel_path, provenance


def _venv_python(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


_SLIM_CHECK_SCRIPT = r"""
import importlib.metadata as md
import importlib.util
import json
import os
import pathlib
import platform
import subprocess
import sys

def _safe_ver(name):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None

expected_version = sys.argv[1]
venv_prefix = pathlib.Path(sys.prefix).resolve()

import fluentkit
pkg_file = pathlib.Path(fluentkit.__file__).resolve()
in_venv = venv_prefix in pkg_file.parents
meta_ver = md.version("PySide6-Fluent-Kit")
has_numpy = importlib.util.find_spec("numpy") is not None

from PySide6.QtCore import QFile
from PySide6.QtWidgets import QApplication
from fluentkit import (
    FluentDataGrid,
    FluentIcon,
    FluentWindow,
    MultiSelectionComboBox,
    NavigationInterface,
    ProCalendarPicker,
    PushButton,
    RangeSlider,
    Theme,
    setTheme,
)
from fluentkit.components.data_workspace.workflow_guard import RequestEpochGuard

core_smoke_symbols = {
    "FluentWindow": FluentWindow,
    "PushButton": PushButton,
    "MultiSelectionComboBox": MultiSelectionComboBox,
    "RangeSlider": RangeSlider,
    "ProCalendarPicker": ProCalendarPicker,
    "FluentDataGrid": FluentDataGrid,
    "RequestEpochGuard": RequestEpochGuard,
}
core_smoke_imports = {name: obj is not None for name, obj in core_smoke_symbols.items()}
core_smoke_ok = all(core_smoke_imports.values())

app = QApplication.instance() or QApplication([])
btn = PushButton("Test")
nav = NavigationInterface()
setTheme(Theme.DARK, save=False)
setTheme(Theme.LIGHT, save=False)

sw = {}
for t in (Theme.LIGHT, Theme.DARK):
    p = FluentIcon.STOP_WATCH.path(t)
    pm = FluentIcon.STOP_WATCH.icon(t).pixmap(24, 24)
    sw[t.name] = {"path": p, "exists": QFile.exists(p), "is_null": pm.isNull(), "size": [pm.width(), pm.height()]}

hy_proc = subprocess.run(
    [
        sys.executable, "-B", "-c",
        "import json; from PySide6.QtCore import QFile; "
        "from fluentkit.hybrid import FluentHybridWindow; "
        "uris=[':/qml/SideNavigation.qml',':/qml/TitleBar.qml',':/qml/NavigationItem.qml',':/qml/Splash.qml',':/qss/qss/light/theme.qss',':/qss/qss/dark/theme.qss']; "
        "print(json.dumps({u: QFile.exists(u) for u in uris}))",
    ],
    cwd=os.getcwd(),
    env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
    capture_output=True,
    text=True,
    timeout=30,
)
hybrid_uris = json.loads(hy_proc.stdout.strip().splitlines()[-1]) if hy_proc.returncode == 0 else {"error": hy_proc.stderr}
hybrid_ok = hy_proc.returncode == 0 and all(hybrid_uris.values())

result = {
    "profile": "slim",
    "package_file": str(pkg_file),
    "in_venv": in_venv,
    "runtime_version": fluentkit.__version__,
    "metadata_version": meta_ver,
    "python_version": platform.python_version(),
    "pyside6_version": _safe_ver("PySide6"),
    "frameless_version": _safe_ver("PySide6-Frameless-Kit"),
    "darkdetect_version": _safe_ver("darkdetect"),
    "version_ok": fluentkit.__version__ == expected_version and meta_ver == expected_version,
    "numpy_installed": has_numpy,
    "stop_watch": sw,
    "stop_watch_ok": all(v["exists"] and not v["is_null"] for v in sw.values()),
    "hybrid_uris": hybrid_uris,
    "hybrid_ok": hybrid_ok,
    "core_smoke_imports": core_smoke_imports,
    "core_smoke_ok": core_smoke_ok,
    "widgets_ok": btn is not None and nav is not None,
}
result["ok"] = (
    result["in_venv"]
    and result["version_ok"]
    and not result["numpy_installed"]
    and result["stop_watch_ok"]
    and result["hybrid_ok"]
    and result["core_smoke_ok"]
    and result["widgets_ok"]
)
print(json.dumps(result, ensure_ascii=False))
"""


_FULL_CHECK_SCRIPT = r"""
import importlib
import importlib.metadata as md
import importlib.util
import json
import pathlib
import platform
import sys
import tempfile

def _safe_ver(name):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None

expected_version = sys.argv[1]
venv_prefix = pathlib.Path(sys.prefix).resolve()

import fluentkit
pkg_file = pathlib.Path(fluentkit.__file__).resolve()
in_venv = venv_prefix in pkg_file.parents
meta_ver = md.version("PySide6-Fluent-Kit")

from PySide6.QtCore import QFile
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

deps = {}
for mod in ("numpy", "scipy", "PIL", "colorthief", "vispy", "OpenGL"):
    try:
        importlib.import_module(mod)
        deps[mod] = True
    except Exception as exc:
        deps[mod] = f"ERROR: {exc}"

from fluentkit.common import image_utils
image_utils_ok = hasattr(image_utils, "gaussianBlur")

try:
    from fluentkit.components.vispy import VispySceneView, scene_assets
    vispy_ok = VispySceneView is not None and scene_assets is not None
    vispy_error = ""
except Exception as exc:
    vispy_ok = False
    vispy_error = str(exc)

echarts_uris = [
    ":/html/html/echarts.html",
    ":/html/html/echarts.min.js",
    ":/html/html/qwebchannel.js",
]
echarts_exists = {u: QFile.exists(u) for u in echarts_uris}
charts_ok = all(echarts_exists.values())

web_dir = pkg_file.parent / "components" / "chat_web" / "web"
web_files = sorted(p.relative_to(web_dir).as_posix() for p in web_dir.rglob("*") if p.is_file()) if web_dir.is_dir() else []
web_ok = (web_dir / "chat.html").is_file() and len(web_files) >= 31

open3d_installed = importlib.util.find_spec("open3d") is not None
open3d_note = "已安装（可选）" if open3d_installed else "未安装（独立可选依赖）"
compressed_pcd_check = "skipped"
if vispy_ok and not open3d_installed:
    try:
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "compressed.pcd"
            p.write_bytes(
                b"# .PCD v0.7\nVERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\n"
                b"TYPE F F F\nCOUNT 1 1 1\nWIDTH 1\nHEIGHT 1\nPOINTS 1\n"
                b"DATA binary_compressed\n\x00\x00\x00\x00\x00\x00\x00\x00"
            )
            scene_assets.read_asset(p)
        compressed_pcd_check = "unexpected_success"
    except Exception as exc:
        msg = str(exc)
        compressed_pcd_check = "ok_clear_message" if "open3d" in msg.lower() else f"error_without_hint: {msg}"

result = {
    "profile": "full",
    "package_file": str(pkg_file),
    "in_venv": in_venv,
    "runtime_version": fluentkit.__version__,
    "metadata_version": meta_ver,
    "python_version": platform.python_version(),
    "pyside6_version": _safe_ver("PySide6"),
    "frameless_version": _safe_ver("PySide6-Frameless-Kit"),
    "darkdetect_version": _safe_ver("darkdetect"),
    "version_ok": fluentkit.__version__ == expected_version and meta_ver == expected_version,
    "deps": deps,
    "image_utils_ok": image_utils_ok,
    "vispy_ok": vispy_ok,
    "vispy_error": vispy_error,
    "echarts_exists": echarts_exists,
    "charts_ok": charts_ok,
    "web_files_count": len(web_files),
    "web_ok": web_ok,
    "open3d_installed": open3d_installed,
    "open3d_note": open3d_note,
    "compressed_pcd_check": compressed_pcd_check,
}
result["ok"] = (
    result["in_venv"]
    and result["version_ok"]
    and all(v is True for v in deps.values())
    and result["image_utils_ok"]
    and result["vispy_ok"]
    and result["charts_ok"]
    and result["web_ok"]
    and result["compressed_pcd_check"] in ("skipped", "ok_clear_message")
)
print(json.dumps(result, ensure_ascii=False))
"""


def verify_wheel_in_venv(
    wheel_path: Path,
    profile: str,
    expected_version: str,
    find_links: Path | None = None,
    no_index: bool = False,
    keep_venvs: bool = False,
    verify_uninstall: bool = True,
) -> dict[str, Any]:
    """在仓库外空虚拟环境中安装并验证指定配置（slim 或 full）。"""
    tmp_root = Path(tempfile.mkdtemp(prefix=f"qfw_verify_{profile}_"))
    venv_dir = tmp_root / "venv"
    outside_cwd = tmp_root / "outside_repo"
    outside_cwd.mkdir(parents=True, exist_ok=True)

    try:
        venv.EnvBuilder(with_pip=True, clear=True).create(str(venv_dir))
        py = _venv_python(venv_dir)

        install_spec = str(wheel_path.resolve()) if profile == "slim" else f"{wheel_path.resolve()}[full]"
        pip_cmd = [str(py), "-B", "-m", "pip", "install", "--quiet"]
        if no_index:
            pip_cmd.append("--no-index")
        if find_links:
            pip_cmd.extend(["--find-links", str(find_links.resolve())])
        pip_cmd.append(install_spec)

        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        clean_env["QT_QPA_PLATFORM"] = "offscreen"

        install_proc = subprocess.run(
            pip_cmd,
            cwd=str(outside_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if install_proc.returncode != 0:
            return {
                "profile": profile,
                "ok": False,
                "stage": "pip_install",
                "returncode": install_proc.returncode,
                "stderr": install_proc.stderr.strip(),
                "stdout": install_proc.stdout.strip(),
            }

        pip_check = subprocess.run(
            [str(py), "-B", "-m", "pip", "check"],
            cwd=str(outside_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=60,
        )

        check_script = _SLIM_CHECK_SCRIPT if profile == "slim" else _FULL_CHECK_SCRIPT
        check_proc = subprocess.run(
            [str(py), "-B", "-c", check_script, expected_version],
            cwd=str(outside_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if check_proc.returncode != 0:
            return {
                "profile": profile,
                "ok": False,
                "stage": "runtime_check",
                "pip_check_ok": pip_check.returncode == 0,
                "pip_check_output": (pip_check.stdout + pip_check.stderr).strip(),
                "returncode": check_proc.returncode,
                "stderr": check_proc.stderr.strip(),
                "stdout": check_proc.stdout.strip(),
            }

        payload = json.loads(check_proc.stdout.strip().splitlines()[-1])
        payload["pip_check_ok"] = pip_check.returncode == 0
        payload["pip_check_output"] = (pip_check.stdout + pip_check.stderr).strip()
        payload["ok"] = bool(payload["ok"] and payload["pip_check_ok"])

        if verify_uninstall and not keep_venvs:
            uninstall_proc = subprocess.run(
                [str(py), "-B", "-m", "pip", "uninstall", "-y", PACKAGE_NAME],
                cwd=str(outside_cwd),
                env=clean_env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            absent_proc = subprocess.run(
                [
                    str(py),
                    "-B",
                    "-c",
                    "import importlib.util; raise SystemExit(0 if importlib.util.find_spec('fluentkit') is None else 1)",
                ],
                cwd=str(outside_cwd),
                env=clean_env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            post_pip_check = subprocess.run(
                [str(py), "-B", "-m", "pip", "check"],
                cwd=str(outside_cwd),
                env=clean_env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            post_absent = absent_proc.returncode == 0
            post_pip_ok = post_pip_check.returncode == 0
            uninstall_ok = (uninstall_proc.returncode == 0) and post_absent and post_pip_ok
            payload["uninstall_checked"] = True
            payload["uninstall_ok"] = uninstall_ok
            payload["post_uninstall_import_absent"] = post_absent
            payload["post_uninstall_pip_check_ok"] = post_pip_ok
            payload["post_uninstall_pip_check_output"] = (
                post_pip_check.stdout + post_pip_check.stderr
            ).strip()
            if uninstall_proc.returncode != 0:
                payload["uninstall_stderr"] = uninstall_proc.stderr.strip()
            payload["ok"] = bool(payload["ok"] and uninstall_ok)
        else:
            payload["uninstall_checked"] = False
            payload["uninstall_ok"] = None
            payload["post_uninstall_import_absent"] = None
            payload["post_uninstall_pip_check_ok"] = None

        return payload
    finally:
        if not keep_venvs:
            shutil.rmtree(tmp_root, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M10.3 干净 wheel 构建与双环境验证")
    parser.add_argument("--out-dir", type=Path, help="构建输出目录（须为空目录）")
    parser.add_argument("--from-git", action="store_true", help="通过 git archive 从干净提交导出源码构建")
    parser.add_argument("--git-ref", default="HEAD", help="--from-git 使用的引用，默认 HEAD")
    parser.add_argument("--no-isolation", action="store_true", help="传给 python -m build 的 --no-isolation")
    parser.add_argument("--check-clean", action="store_true", help="要求工作区无未提交改动")
    parser.add_argument("--check-changelog", action="store_true", help="要求 CHANGELOG.md 包含当前版本条目")
    parser.add_argument("--verify-wheel", type=Path, help="直接验证已有 wheel，跳过构建")
    parser.add_argument("--provenance", type=Path, help="配合 --verify-wheel 校验来源 SHA-256、版本与 Python 文件集合")
    parser.add_argument("--expected-git-ref", help="配合 --verify-wheel 与指定 git commit 核对 Python 文件集合")
    parser.add_argument(
        "--verify-envs",
        default="",
        help="逗号分隔的验证环境列表：slim,full",
    )
    parser.add_argument("--find-links", type=Path, help="传给 pip install 的本地 wheel 源目录")
    parser.add_argument("--no-index", action="store_true", help="离线安装，不访问 PyPI")
    parser.add_argument("--keep-venvs", action="store_true", help="保留临时虚拟环境便于排查")
    parser.add_argument("--no-verify-uninstall", action="store_true", help="跳过卸载与卸载后一致性验证")
    parser.add_argument("--report", type=Path, help="验证报告 JSON 输出路径")
    args = parser.parse_args(argv)

    if args.verify_wheel:
        wheel_path = args.verify_wheel.resolve()
        if not wheel_path.is_file():
            raise FileNotFoundError(f"wheel 不存在: {wheel_path}")

        expected_sha256: str | None = None
        expected_py_files: set[str] | None = None
        provenance_data: dict[str, Any] | None = None
        source_ref_used: str | None = None

        if args.provenance:
            provenance_data = json.loads(args.provenance.read_text(encoding="utf-8"))
            expected_version = str(provenance_data["version"])
            prov_insp = provenance_data.get("inspection", {})
            expected_sha256 = prov_insp.get("wheel_sha256")
            if isinstance(prov_insp.get("python_files"), list):
                expected_py_files = set(prov_insp["python_files"])
            source_ref_used = f"provenance:{args.provenance.name}"

        if args.expected_git_ref:
            pinned_expected = _resolve_git_commit(args.expected_git_ref)
            git_py_files = _list_git_python_files(pinned_expected)
            expected_py_files = git_py_files
            if not args.provenance:
                ver_blob = _run_git(["show", f"{pinned_expected}:fluentkit/_version.py"])
                if not ver_blob:
                    raise RuntimeError(f"commit {pinned_expected} 中未找到 fluentkit/_version.py")
                tree = ast.parse(_normalize_newlines(ver_blob))
                parsed_ver = None
                for node in tree.body:
                    if isinstance(node, ast.Assign):
                        for target in node.targets:
                            if isinstance(target, ast.Name) and target.id == "__version__":
                                parsed_ver = str(ast.literal_eval(node.value)).strip()
                if not parsed_ver:
                    raise RuntimeError(f"无法从 {pinned_expected}:fluentkit/_version.py 解析 __version__")
                expected_version = parsed_ver
            source_ref_used = pinned_expected

        if not args.provenance and not args.expected_git_ref:
            expected_version = read_static_version()
            expected_py_files = _list_source_python_files(REPO_ROOT)
            source_ref_used = "working-tree"

        report: dict[str, Any] = {
            "expected_version": expected_version,
            "expected_source_ref": source_ref_used,
            "changelog_has_version": (
                provenance_data["changelog_has_version"]
                if provenance_data is not None and "changelog_has_version" in provenance_data
                else check_changelog_version(expected_version)
            ),
            "inspection": inspect_wheel(
                wheel_path,
                expected_version=expected_version,
                expected_python_files=expected_py_files,
                expected_sha256=expected_sha256,
            ),
        }
        if provenance_data is not None:
            report["provenance_git"] = provenance_data.get("git")
        ok = bool(report["inspection"]["ok"])
    else:
        out_dir = (args.out_dir or Path(tempfile.mkdtemp(prefix="qfw_wheel_out_"))).resolve()
        wheel_path, provenance = build_wheel(
            out_dir=out_dir,
            from_git=args.from_git,
            git_ref=args.git_ref,
            no_isolation=args.no_isolation,
            check_clean=args.check_clean,
            check_changelog=args.check_changelog,
        )
        expected_version = str(provenance["version"])
        report = {
            "expected_version": expected_version,
            "expected_source_ref": provenance["git_ref"],
            "changelog_has_version": provenance["changelog_has_version"],
            "out_dir": str(out_dir),
            "provenance": provenance,
            "inspection": provenance["inspection"],
        }
        ok = bool(provenance["inspection"]["ok"])
        print(
            f"[build] ok={ok} wheel={wheel_path.name} "
            f"commit={provenance['git']['short_commit']} "
            f"py={provenance['inspection']['python_files_count']} "
            f"web={provenance['inspection']['chat_web_files_count']} "
            f"sha256={provenance['inspection']['wheel_sha256']}"
        )

    profiles = [p.strip() for p in args.verify_envs.split(",") if p.strip()]
    if profiles:
        report["verifications"] = {}
        for profile in profiles:
            if profile not in ("slim", "full"):
                raise ValueError(f"不支持的验证环境: {profile}")
            res = verify_wheel_in_venv(
                wheel_path=wheel_path,
                profile=profile,
                expected_version=expected_version,
                find_links=args.find_links,
                no_index=args.no_index,
                keep_venvs=args.keep_venvs,
                verify_uninstall=not args.no_verify_uninstall,
            )
            report["verifications"][profile] = res
            print(f"[verify:{profile}] ok={res['ok']}")
            if not res["ok"]:
                ok = False

    report["ok"] = ok
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
