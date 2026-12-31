# coding:utf-8
"""Build standalone Windows x64 executable (Nuitka) and Inno Setup installer for Liber Unified Gallery.

All build outputs, logs, dist folders, and installers are written to the git-ignored
``build/gallery_installer`` directory inside the repository by default, so they are
never committed or pushed to the remote.

Usage examples:
    python packaging/build_gallery_installer.py --dry-run
    python packaging/build_gallery_installer.py --mode prod --installer full
    python packaging/build_gallery_installer.py --mode dev --installer none
    python packaging/build_gallery_installer.py --installer-only --output-dir D:\\builds\\gallery
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
ENTRY_SCRIPT = REPO_ROOT / "packaging" / "gallery_entry.py"
ISS_SCRIPT = REPO_ROOT / "packaging" / "installer" / "gallery.iss"
ICON_FILE = REPO_ROOT / "examples" / "liber_gallery" / "assets" / "gallery_icon.ico"

APP_NAME = "PySide6-Fluent-Kit Gallery"
APP_DISPLAY_VERSION = "2.1.2"
APP_NUMERIC_VERSION = "2.1.2.0"
EXE_NAME = "LiberGallery.exe"
INSTALLER_BASENAME = f"PySide6-Fluent-Kit-Gallery_Setup_{APP_DISPLAY_VERSION}_x64"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "build" / "gallery_installer"

EXCLUDED_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", "tests"}
EXCLUDED_EXTS = {".pyc", ".pyo"}


def find_iscc() -> Optional[Path]:
    """Locate Inno Setup 6 compiler (ISCC.exe) automatically."""
    candidates: List[Path] = []
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(Path(local_app) / "Programs" / "Inno Setup 6" / "ISCC.exe")
    for env_key in ("ProgramFiles(x86)", "ProgramFiles"):
        pf = os.environ.get(env_key)
        if pf:
            candidates.append(Path(pf) / "Inno Setup 6" / "ISCC.exe")
    on_path = shutil.which("ISCC") or shutil.which("iscc")
    if on_path:
        candidates.append(Path(on_path))

    for p in candidates:
        if p.exists():
            return p.resolve()
    return None


def _copy_tree_filtered(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)

    def _ignore(dirpath: str, names: List[str]) -> List[str]:
        ignored: List[str] = []
        for n in names:
            if n in EXCLUDED_DIRS:
                ignored.append(n)
            elif Path(n).suffix.lower() in EXCLUDED_EXTS:
                ignored.append(n)
        return ignored

    shutil.copytree(src, dst, ignore=_ignore)


def _locate_package_dir(module_name: str, python_exe: str) -> Path:
    code = f"import {module_name}, pathlib; print(pathlib.Path({module_name}.__file__).resolve().parent)"
    res = subprocess.run([python_exe, "-B", "-c", code], capture_output=True, text=True, check=True)
    return Path(res.stdout.strip())


def build_nuitka_command(python_exe: str, build_dir: Path, mode: str) -> List[str]:
    cmd: List[str] = [
        python_exe,
        "-m",
        "nuitka",
        "--mode=standalone",
        "--msvc=latest",
        "--lto=no",
        "--assume-yes-for-downloads",
        "--enable-plugin=pyside6",
        "--include-qt-plugins=platforms,imageformats,styles,iconengines",
        f"--output-dir={build_dir}",
        f"--output-filename={EXE_NAME}",
        f"--windows-company-name=PySide6-Fluent-Kit",
        f"--windows-product-name={APP_NAME}",
        f"--windows-file-version={APP_NUMERIC_VERSION}",
        f"--windows-product-version={APP_NUMERIC_VERSION}",
        f"--windows-file-description={APP_NAME}",
        "--windows-console-mode=disable" if mode == "prod" else "--windows-console-mode=force",
    ]
    if ICON_FILE.exists():
        cmd.append(f"--windows-icon-from-ico={ICON_FILE}")

    # Keep project packages and third-party runtime dependencies uncompiled: only the
    # entry script and PySide6 runtime are processed by Nuitka, mirroring MooeTool's
    # approach where dependency packages are copied into the dist instead of compiled.
    for mod in (
        "fluentkit",
        "framelesskit",
        "examples",
        "numpy",
        "scipy",
        "PIL",
        "vispy",
        "freetype",
        "kiwisolver",
        "jaraco",
    ):
        cmd.append(f"--nofollow-import-to={mod}")

    # Explicitly include Qt subsystems needed by ECharts WebEngine, Vispy OpenGL, SVG, XML
    for mod in (
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "PySide6.QtSvg",
        "PySide6.QtSvgWidgets",
        "PySide6.QtXml",
        "PySide6.QtNetwork",
        "PySide6.QtOpenGL",
        "PySide6.QtOpenGLWidgets",
        "PySide6.QtWebChannel",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtPrintSupport",
        "PySide6.QtPositioning",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtTest",
    ):
        cmd.append(f"--include-module={mod}")

    # Tiny pure-Python/binary helpers compiled or bundled by Nuitka; large scientific,
    # imaging and plotting dependencies (numpy/scipy/PIL/vispy/etc.) are copied as-is in
    # copy_runtime_sources() instead of being compiled.
    for pkg in ("darkdetect", "colorthief", "shiboken6"):
        cmd.append(f"--include-package={pkg}")

    # Windows pywin32 helpers used by framelesskit
    for mod in ("win32api", "win32con", "win32gui", "win32print", "pywintypes", "win32com"):
        cmd.append(f"--include-module={mod}")

    # Stdlib modules needed at runtime by the uncompiled third-party packages
    # (numpy / scipy / PIL / vispy / freetype / kiwisolver / etc.). Nuitka only
    # analyzes compiled modules, so these are declared explicitly.
    for mod in _REQUIRED_STDLIB_MODULES:
        cmd.append(f"--include-module={mod}")

    # Exclude unrelated heavy dev/scientific packages
    for excl in ("open3d", "matplotlib", "tkinter", "pytest", "IPython", "jupyter"):
        cmd.append(f"--nofollow-import-to={excl}")

    cmd.append(str(ENTRY_SCRIPT))
    return cmd


_COPIED_EXAMPLE_SUBDIRS = (
    "liber_gallery",
    "gallery",
    "vispy",
    "widgets",
    "app_workflows",
    "data_workspace",
    "workspace",
)


def copy_runtime_sources(dist_dir: Path, python_exe: str) -> None:
    """Copy uncompiled packages and Gallery example sources/resources into main.dist."""
    print("[post-build] Copying fluentkit & framelesskit packages...")
    qfw_src = REPO_ROOT / "fluentkit"
    _copy_tree_filtered(qfw_src, dist_dir / "fluentkit")

    qfw_frame_src = _locate_package_dir("framelesskit", python_exe)
    _copy_tree_filtered(qfw_frame_src, dist_dir / "framelesskit")

    # Copy third-party runtime packages as-is (not compiled by Nuitka)
    _copy_third_party_runtime(dist_dir, python_exe)

    # Ensure examples trees needed by unified Gallery, official demos, M14 & M28 launchers are present
    print(f"[post-build] Copying examples subdirs: {', '.join(_COPIED_EXAMPLE_SUBDIRS)}...")
    examples_dst = dist_dir / "examples"
    examples_dst.mkdir(parents=True, exist_ok=True)
    examples_init = REPO_ROOT / "examples" / "__init__.py"
    if examples_init.exists():
        shutil.copy2(examples_init, examples_dst / "__init__.py")
    for sub in _COPIED_EXAMPLE_SUBDIRS:
        src = REPO_ROOT / "examples" / sub
        if src.exists():
            _copy_tree_filtered(src, examples_dst / sub)

    # Ensure QtWebEngine helper files exist in dist_dir (copy fallback from PySide6 if Nuitka omitted any)
    _ensure_webengine_assets(dist_dir, python_exe)

    # Drop Qt's bundled software OpenGL DLL: it can stall Vispy/QOpenGLWidget creation
    # in the frozen app on native Windows; system desktop OpenGL is used instead.
    sw_gl = dist_dir / "opengl32sw.dll"
    if sw_gl.exists():
        try:
            sw_gl.unlink()
            print("[post-build] Removed bundled software OpenGL (opengl32sw.dll) to use system OpenGL")
        except OSError as exc:
            print(f"[warn] Could not remove opengl32sw.dll: {exc}")


_COPIED_RUNTIME_PACKAGES = (
    "PIL",
    "charset_normalizer",
    "freetype",
    "hsluv.py",
    "jaraco",
    "kiwisolver",
    "numpy",
    "numpy.libs",
    "packaging",
    "scipy",
    "scipy.libs",
    "vispy",
)

# Stdlib modules imported transitively by the copied runtime packages.
_REQUIRED_STDLIB_MODULES = (
    "_compat_pickle",
    "_compression",
    "argparse",
    "ast",
    "base64",
    "bisect",
    "bz2",
    "calendar",
    "collections.abc",
    "concurrent",
    "concurrent.futures",
    "contextvars",
    "copy",
    "csv",
    "ctypes",
    "ctypes._endian",
    "ctypes.util",
    "ctypes.wintypes",
    "dataclasses",
    "datetime",
    "difflib",
    "dis",
    "email",
    "email._encoded_words",
    "email._parseaddr",
    "email._policybase",
    "email.base64mime",
    "email.charset",
    "email.encoders",
    "email.errors",
    "email.feedparser",
    "email.header",
    "email.iterators",
    "email.message",
    "email.parser",
    "email.quoprimime",
    "email.utils",
    "encodings.cp437",
    "fileinput",
    "getopt",
    "gettext",
    "gzip",
    "hashlib",
    "heapq",
    "hmac",
    "http",
    "http.client",
    "importlib",
    "importlib.abc",
    "importlib.metadata",
    "importlib.metadata._adapters",
    "importlib.metadata._collections",
    "importlib.metadata._functools",
    "importlib.metadata._itertools",
    "importlib.metadata._meta",
    "importlib.metadata._text",
    "importlib.resources",
    "importlib.resources._adapters",
    "importlib.resources._common",
    "importlib.resources._legacy",
    "importlib.resources.abc",
    "inspect",
    "linecache",
    "locale",
    "logging",
    "lzma",
    "nturl2path",
    "numbers",
    "opcode",
    "pickle",
    "pkgutil",
    "platform",
    "pprint",
    "pydoc",
    "quopri",
    "random",
    "secrets",
    "selectors",
    "shutil",
    "signal",
    "socket",
    "ssl",
    "statistics",
    "string",
    "struct",
    "subprocess",
    "tempfile",
    "textwrap",
    "timeit",
    "token",
    "tokenize",
    "traceback",
    "typing",
    "unittest",
    "unittest.case",
    "unittest.loader",
    "unittest.main",
    "unittest.result",
    "unittest.runner",
    "unittest.signals",
    "unittest.suite",
    "unittest.util",
    "urllib",
    "urllib.error",
    "urllib.parse",
    "urllib.request",
    "urllib.response",
    "weakref",
    "winreg",
    "zipfile",
)


def _site_packages_dir(python_exe: str) -> Path:
    code = "import sysconfig; print(sysconfig.get_paths()['purelib'])"
    res = subprocess.run(
        [python_exe, "-B", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(res.stdout.strip())


def _copy_third_party_runtime(dist_dir: Path, python_exe: str) -> None:
    """Copy uncompiled third-party runtime dependencies from the build environment."""
    print("[post-build] Copying third-party runtime packages (uncompiled)...")
    try:
        site_dir = _site_packages_dir(python_exe)
    except Exception as exc:
        print(f"[warn] Could not locate site-packages: {exc}")
        return
    for name in _COPIED_RUNTIME_PACKAGES:
        src = site_dir / name
        if not src.exists():
            print(f"[warn] Runtime package not found in build environment: {name}")
            continue
        dst = dist_dir / name
        if src.is_dir():
            _copy_tree_filtered(src, dst)
        else:
            shutil.copy2(src, dst)
        print(f"[post-build] Copied runtime package: {name}")


def _ensure_webengine_assets(dist_dir: Path, python_exe: str) -> None:
    pyside_dir = _locate_package_dir("PySide6", python_exe)
    dst_pyside = dist_dir / "PySide6"
    dst_pyside.mkdir(parents=True, exist_ok=True)

    for rel_name in ("QtWebEngineProcess.exe",):
        src = pyside_dir / rel_name
        dst = dst_pyside / rel_name
        if src.exists() and not dst.exists() and not (dist_dir / rel_name).exists():
            print(f"[post-build] Copying missing WebEngine binary: {rel_name}")
            shutil.copy2(src, dst)

    for folder in ("resources", os.path.join("translations", "qtwebengine_locales")):
        src = pyside_dir / folder
        dst = dst_pyside / folder
        if src.exists() and not dst.exists():
            print(f"[post-build] Copying missing WebEngine folder: {folder}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst)


def verify_dist_layout(dist_dir: Path) -> List[str]:
    """Return list of missing critical files in main.dist (empty means OK)."""
    checks = [
        dist_dir / EXE_NAME,
        dist_dir / "fluentkit" / "_rc" / "html",
        dist_dir / "fluentkit" / "_version.py",
        dist_dir / "fluentkit" / "components" / "data_workspace" / "remote_selector.py",
        dist_dir / "fluentkit" / "components" / "data_workspace" / "_remote_selector_views.py",
        dist_dir / "fluentkit" / "components" / "data_workspace" / "async_wizard.py",
        dist_dir / "framelesskit" / "__init__.py",
        dist_dir / "framelesskit" / "titlebar" / "__init__.py",
        dist_dir / "framelesskit" / "windows" / "backdrop.py",
        dist_dir / "framelesskit" / "windows" / "window_effect.py",
        dist_dir / "framelesskit" / "_rc" / "resource.py",
        dist_dir / "numpy" / "__init__.py",
        dist_dir / "scipy" / "__init__.py",
        dist_dir / "PIL" / "__init__.py",
        dist_dir / "vispy" / "__init__.py",
        dist_dir / "examples" / "liber_gallery" / "gallery_window.py",
        dist_dir / "examples" / "gallery" / "app" / "common" / "resource.py",
        dist_dir / "examples" / "app_workflows" / "remote_selector_app.py",
        dist_dir / "examples" / "app_workflows" / "async_form_wizard_app.py",
        dist_dir / "examples" / "app_workflows" / "filter_batch_edit_app.py",
        dist_dir / "examples" / "app_workflows" / "drop_import_pipeline_app.py",
        dist_dir / "examples" / "data_workspace" / "m14_data_workspace_demo.py",
        dist_dir / "examples" / "workspace" / "m14_workspace_demo.py",
    ]
    missing = [str(p) for p in checks if not p.exists()]
    if not (
        (dist_dir / "PySide6" / "QtWebEngineProcess.exe").exists()
        or (dist_dir / "QtWebEngineProcess.exe").exists()
    ):
        missing.append("QtWebEngineProcess.exe")
    if not (
        (dist_dir / "PySide6" / "resources").exists()
        or (dist_dir / "resources").exists()
    ):
        missing.append("PySide6/resources")
    return missing


def build_iscc_command(iscc_path: Path, dist_dir: Path, installer_dir: Path) -> List[str]:
    return [
        str(iscc_path),
        f"/DMyAppName={APP_NAME}",
        f"/DMyAppDisplayVersion={APP_DISPLAY_VERSION}",
        f"/DMyAppNumericVersion={APP_NUMERIC_VERSION}",
        f"/DMyAppExeName={EXE_NAME}",
        f"/DMyDistDir={dist_dir}",
        f"/DMyOutputDir={installer_dir}",
        f"/DMyOutputBaseFilename={INSTALLER_BASENAME}",
        f"/DMyIconFile={ICON_FILE}",
        str(ISS_SCRIPT),
    ]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build Liber Unified Gallery standalone exe & Inno Setup installer.")
    p.add_argument("--mode", choices=("dev", "prod"), default="prod", help="dev=console enabled, prod=GUI subsystem")
    p.add_argument("--installer", choices=("none", "full"), default="full", help="Whether to build Inno Setup installer")
    p.add_argument("--installer-only", action="store_true", help="Skip Nuitka compile and build installer from existing dist")
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory (default: <repo>/build/gallery_installer, ignored by .gitignore)")
    p.add_argument("--dry-run", action="store_true", help="Print planned commands and exit without building")
    p.add_argument("--python", default=sys.executable, help="Python executable used to invoke Nuitka")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    output_dir = args.output_dir.resolve()
    nuitka_dir = output_dir / "nuitka_build"
    dist_dir = nuitka_dir / "gallery_entry.dist"
    installer_dir = output_dir / "installer"
    log_dir = output_dir / "logs"

    iscc = find_iscc()
    nuitka_cmd = build_nuitka_command(args.python, nuitka_dir, args.mode)
    iscc_cmd = build_iscc_command(iscc, dist_dir, installer_dir) if iscc else None

    print(f"Repository : {REPO_ROOT}")
    print(f"Output dir : {output_dir}")
    print(f"Dist dir   : {dist_dir}")
    print(f"Installer  : {installer_dir / (INSTALLER_BASENAME + '.exe')}")
    print(f"Python     : {args.python}")
    print(f"ISCC       : {iscc or '(not found)'}")

    if args.dry_run:
        if not args.installer_only:
            print("\n[dry-run] Nuitka command:")
            print(" ".join(f'"{c}"' if " " in c else c for c in nuitka_cmd))
        if args.installer == "full" or args.installer_only:
            print("\n[dry-run] ISCC command:")
            if iscc_cmd:
                print(" ".join(f'"{c}"' if " " in c else c for c in iscc_cmd))
            else:
                print("(ISCC.exe not found)")
        return 0

    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    if not args.installer_only:
        nuitka_dir.mkdir(parents=True, exist_ok=True)
        nuitka_log = log_dir / f"nuitka_{args.mode}.log"
        t0 = time.time()
        print(f"\n[1/2] Running Nuitka ({args.mode}) -> log: {nuitka_log}")
        with nuitka_log.open("w", encoding="utf-8", errors="replace") as lf:
            proc = subprocess.Popen(
                nuitka_cmd,
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                lf.write(line)
                lf.flush()
                if any(k in line for k in ("Nuitka:", "FATAL", "ERROR", "Successfully", "Copying")):
                    print(line, end="", flush=True)
            rc = proc.wait()
        if rc != 0:
            print(f"\n[error] Nuitka failed with exit code {rc}. See {nuitka_log}")
            return rc
        print(f"[1/2] Nuitka finished in {time.time() - t0:.1f}s")

        copy_runtime_sources(dist_dir, args.python)
        missing = verify_dist_layout(dist_dir)
        if missing:
            print("[error] Missing critical runtime files in dist:")
            for m in missing:
                print(f"  - {m}")
            return 2
        print(f"[post-build] Dist verification passed: {dist_dir}")

    if args.installer == "full" or args.installer_only:
        if not iscc:
            print("[error] Inno Setup 6 ISCC.exe not found.")
            return 3
        if not dist_dir.exists():
            print(f"[error] Dist directory does not exist: {dist_dir}")
            return 4
        installer_dir.mkdir(parents=True, exist_ok=True)
        iscc_log = log_dir / "iscc.log"
        t1 = time.time()
        print(f"\n[2/2] Running Inno Setup -> log: {iscc_log}")
        res = subprocess.run(
            iscc_cmd,
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        iscc_log.write_text(res.stdout, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            print(res.stdout[-2000:])
            print(f"\n[error] ISCC failed with exit code {res.returncode}. See {iscc_log}")
            return res.returncode

        setup_exe = installer_dir / f"{INSTALLER_BASENAME}.exe"
        size_bytes = setup_exe.stat().st_size
        digest = sha256_file(setup_exe)
        print(f"[2/2] Installer built in {time.time() - t1:.1f}s")
        print(f"      Path   : {setup_exe}")
        print(f"      Size   : {size_bytes:,} bytes ({size_bytes / (1024 * 1024):.2f} MiB)")
        print(f"      SHA256 : {digest}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
