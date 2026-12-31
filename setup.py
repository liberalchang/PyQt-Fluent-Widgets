import ast
import os
from pathlib import Path
import posixpath
import re
import shutil
import tempfile
from typing import Tuple
from urllib.parse import quote, unquote
import zipfile

import setuptools

try:
    from wheel.bdist_wheel import bdist_wheel as _BaseBdistWheel
except ImportError:  # pragma: no cover - fallback when wheel is unavailable
    try:
        from setuptools.command.bdist_wheel import bdist_wheel as _BaseBdistWheel  # type: ignore[no-redef]
    except ImportError:
        _BaseBdistWheel = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent
GITHUB_REPO_URL = "https://github.com/liberalchang/PySide6-Fluent-Kit"
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})")


def _read_version() -> str:
    """Read package version statically without importing fluentkit or Qt."""
    version_file = Path(__file__).resolve().parent / 'fluentkit' / '_version.py'
    tree = ast.parse(version_file.read_text(encoding='utf-8'), filename=str(version_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == '__version__':
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
    raise RuntimeError(f"Cannot read __version__ statically from {version_file}")


def _split_link_destination(raw_dest: str) -> Tuple[str, str]:
    """Split Markdown destination into (url_part, trailing_title_suffix)."""
    leading_ws = len(raw_dest) - len(raw_dest.lstrip())
    stripped = raw_dest[leading_ws:]
    if not stripped:
        return raw_dest, ""

    if stripped.startswith("<"):
        close_idx = stripped.find(">")
        if close_idx != -1:
            return stripped[1:close_idx], stripped[close_idx + 1:]

    # Only split off an optional Markdown link title (", ' or ( after whitespace).
    match = re.search(r"\s+(?=[\"'(])", stripped)
    if match:
        return stripped[:match.start()], stripped[match.start():]
    return stripped, ""


def _rewrite_relative_target(
    raw_dest: str,
    *,
    is_image: bool,
    repo_root: Path,
    version: str,
) -> str:
    """Rewrite a relative Markdown link/image target to a tagged GitHub URL."""
    url_part, suffix = _split_link_destination(raw_dest)
    candidate = url_part.strip()
    if (
        not candidate
        or candidate.startswith(("#", "//", "/"))
        or _SCHEME_RE.match(candidate)
    ):
        return raw_dest

    fragment = ""
    query = ""
    if "#" in candidate:
        candidate, fragment = candidate.split("#", 1)
        fragment = "#" + quote(unquote(fragment), safe="-._~!$&'()*+,;=:@/?")
    if "?" in candidate:
        candidate, query = candidate.split("?", 1)
        query = "?" + quote(unquote(query), safe="-._~!$&'()*+,;=:@/?")

    decoded = unquote(candidate).replace("\\", "/")
    has_trailing_slash = decoded.endswith("/")
    normalized = posixpath.normpath(decoded)
    if normalized == "..":
        return raw_dest
    if normalized.startswith("../"):
        return raw_dest

    tag = f"v{version}"
    if normalized == ".":
        if is_image:
            return raw_dest
        rewritten = f"{GITHUB_REPO_URL}/tree/{tag}"
    else:
        local_path = repo_root / normalized
        if local_path.exists():
            is_dir = local_path.is_dir()
        else:
            is_dir = has_trailing_slash

        if is_dir:
            kind = "tree"
        elif is_image:
            kind = "raw"
        else:
            kind = "blob"

        encoded_path = quote(normalized, safe="/")
        rewritten = f"{GITHUB_REPO_URL}/{kind}/{tag}/{encoded_path}"

    return f"{rewritten}{query}{fragment}{suffix}"


def _is_escaped(text: str, index: int) -> bool:
    backslashes = 0
    pos = index - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _inline_code_spans(line: str) -> Tuple[Tuple[int, int], ...]:
    """Return sorted non-overlapping (start, end) ranges for inline backtick spans."""
    if "`" not in line:
        return ()
    spans = []
    pos = 0
    while pos < len(line):
        tick = line.find("`", pos)
        if tick == -1:
            break
        run_end = tick
        while run_end < len(line) and line[run_end] == "`":
            run_end += 1
        fence = line[tick:run_end]
        close_start = run_end
        found_close = -1
        while close_start < len(line):
            idx = line.find(fence, close_start)
            if idx == -1:
                break
            after = idx + len(fence)
            if (idx == run_end or line[idx - 1] != "`") and (after == len(line) or line[after] != "`"):
                found_close = after
                break
            close_start = idx + 1
        if found_close == -1:
            pos = run_end
        else:
            spans.append((tick, found_close))
            pos = found_close
    return tuple(spans)


def _in_spans(index: int, spans: Tuple[Tuple[int, int], ...]) -> bool:
    for start, end in spans:
        if start <= index < end:
            return True
        if index < start:
            return False
    return False


def _find_matching_open_bracket(
    text: str,
    close_idx: int,
    code_spans: Tuple[Tuple[int, int], ...] = (),
) -> int:
    depth = 1
    pos = close_idx - 1
    while pos >= 0:
        if _in_spans(pos, code_spans):
            pos -= 1
            continue
        ch = text[pos]
        if ch == "]" and not _is_escaped(text, pos):
            depth += 1
        elif ch == "[" and not _is_escaped(text, pos):
            depth -= 1
            if depth == 0:
                return pos
        pos -= 1
    return -1


def _find_matching_close_paren(
    text: str,
    open_idx: int,
    code_spans: Tuple[Tuple[int, int], ...] = (),
) -> int:
    depth = 1
    pos = open_idx + 1
    in_angle = False
    while pos < len(text):
        if _in_spans(pos, code_spans):
            pos += 1
            continue
        ch = text[pos]
        if ch == "\\" and pos + 1 < len(text):
            pos += 2
            continue
        if in_angle:
            if ch == ">":
                in_angle = False
        elif ch == "<" and text[open_idx + 1:pos].strip() == "":
            in_angle = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return pos
        pos += 1
    return -1


def _rewrite_non_fence_line(line: str, *, repo_root: Path, version: str) -> str:
    """Rewrite relative links on a single line while preserving inline code spans."""
    if "](" not in line:
        return line

    code_spans = _inline_code_spans(line)
    # Collect replacements across the full line so code-formatted labels like
    # [`CHANGELOG.md`](CHANGELOG.md) still resolve their outer link brackets.
    replacements = []
    search_from = 0
    while search_from < len(line):
        marker = line.find("](", search_from)
        if marker == -1:
            break
        if _in_spans(marker, code_spans) or _in_spans(marker + 1, code_spans) or _is_escaped(line, marker):
            search_from = marker + 2
            continue
        open_bracket = _find_matching_open_bracket(line, marker, code_spans)
        if open_bracket == -1:
            search_from = marker + 2
            continue
        open_paren = marker + 1
        close_paren = _find_matching_close_paren(line, open_paren, code_spans)
        if close_paren == -1:
            search_from = marker + 2
            continue

        is_image = (
            open_bracket > 0
            and line[open_bracket - 1] == "!"
            and not _in_spans(open_bracket - 1, code_spans)
            and not _is_escaped(line, open_bracket - 1)
        )
        raw_dest = line[open_paren + 1:close_paren]
        new_dest = _rewrite_relative_target(
            raw_dest,
            is_image=is_image,
            repo_root=repo_root,
            version=version,
        )
        if new_dest != raw_dest:
            replacements.append((open_paren + 1, close_paren, new_dest))
        search_from = marker + 2

    if not replacements:
        return line

    result = line
    for start, end, new_dest in reversed(replacements):
        result = result[:start] + new_dest + result[end:]
    return result


def _rewrite_markdown_links(markdown_text: str, *, repo_root: Path, version: str) -> str:
    """Rewrite relative Markdown links/images to version-tagged GitHub URLs.

    Preserves fenced code blocks, inline code spans, and absolute URLs.
    """
    out_lines = []
    fence_char = ""
    fence_len = 0
    for line in markdown_text.splitlines(keepends=True):
        if fence_char:
            out_lines.append(line)
            close_match = re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*\r?\n?$", line)
            if close_match:
                fence_char = ""
                fence_len = 0
            continue

        open_match = _FENCE_OPEN_RE.match(line)
        if open_match:
            token = open_match.group(1)
            fence_char = token[0]
            fence_len = len(token)
            out_lines.append(line)
            continue

        out_lines.append(_rewrite_non_fence_line(line, repo_root=repo_root, version=version))
    return "".join(out_lines)


def _build_long_description(version: str, repo_root: Path = REPO_ROOT) -> str:
    """Build PyPI long_description from README.md without mutating the source file."""
    readme_text = (repo_root / 'README.md').read_text(encoding='utf-8')
    return _rewrite_markdown_links(readme_text, repo_root=repo_root, version=version)


def _is_matching_dist_info(dirname: str, expected_dist_name: str, expected_version: str) -> bool:
    """Return True if dirname matches <dist>-<version>.dist-info per PEP 427."""
    if not dirname.endswith(".dist-info"):
        return False
    stem = dirname[:-len(".dist-info")]
    parts = stem.split("-", 1)
    if len(parts) != 2:
        return False
    dist_part, ver_part = parts
    norm_expected = re.sub(r"[-_.]+", "_", expected_dist_name).lower()
    norm_actual = re.sub(r"[-_.]+", "_", dist_part).lower()
    return norm_actual == norm_expected and ver_part == expected_version


def _verify_built_wheel_archive(wheel_path: Path, expected_dist_name: str, expected_version: str) -> None:
    """Reject any wheel containing unsafe/duplicate paths, pseudo root files, or mismatched dist-info."""
    top_level = set()
    dist_info_dirs = set()
    seen_raw = set()
    seen_trimmed = set()
    duplicates = []

    with zipfile.ZipFile(wheel_path, "r") as zf:
        infos = list(zf.infolist())

    for zi in infos:
        raw = zi.orig_filename
        if raw in seen_raw:
            duplicates.append(raw)
        seen_raw.add(raw)
        if not raw or "\x00" in raw or "\\" in raw:
            raise RuntimeError(f"Refusing wheel with unsafe archive path: {raw!r}")
        if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
            raise RuntimeError(f"Refusing wheel with absolute archive path: {raw!r}")
        is_dir = raw.endswith("/") or zi.is_dir()
        trimmed = raw[:-1] if raw.endswith("/") else raw
        if trimmed in seen_trimmed:
            duplicates.append(raw)
        seen_trimmed.add(trimmed)
        parts = trimmed.split("/")
        if any(seg in ("", ".", "..") for seg in parts):
            raise RuntimeError(f"Refusing wheel with non-canonical archive path: {raw!r}")
        if len(parts) == 1 and not is_dir:
            raise RuntimeError(f"Refusing wheel with root-level file entry: {raw!r}")
        top = parts[0]
        top_level.add(top)
        if top.endswith(".dist-info"):
            dist_info_dirs.add(top)

    if duplicates:
        raise RuntimeError(f"Refusing wheel with duplicate archive entries: {sorted(set(duplicates))}")

    matching_dist_info = [
        d for d in dist_info_dirs if _is_matching_dist_info(d, expected_dist_name, expected_version)
    ]
    unexpected = sorted(top_level - {"fluentkit"} - set(matching_dist_info))
    if unexpected or len(dist_info_dirs) != 1 or len(matching_dist_info) != 1:
        raise RuntimeError(
            f"Built wheel {wheel_path.name} failed top-level allowlist check: "
            f"top_level={sorted(top_level)}, dist_info={sorted(dist_info_dirs)}"
        )


def _make_cmdclass() -> dict:
    if _BaseBdistWheel is None:
        return {}

    class _CleanStageBdistWheel(_BaseBdistWheel):
        """Build wheels in an isolated temporary stage so stale build/lib/ caches cannot leak in."""

        def run(self) -> None:
            orig_bdist_dir = self.bdist_dir
            orig_dist_dir = self.dist_dir
            build_cmd = self.get_finalized_command("build")
            build_py_cmd = self.get_finalized_command("build_py")
            orig_build_base = build_cmd.build_base
            orig_build_lib = build_cmd.build_lib
            orig_build_temp = build_cmd.build_temp
            orig_py_build_lib = build_py_cmd.build_lib

            final_dist_dir = Path(orig_dist_dir) if orig_dist_dir else Path("dist")
            dist_files_before = len(self.distribution.dist_files)

            with tempfile.TemporaryDirectory(prefix="fluentkit_wheel_stage_") as stage:
                stage_path = Path(stage)
                stage_lib = str(stage_path / "lib")
                stage_temp = str(stage_path / "temp")
                stage_bdist = str(stage_path / "bdist")
                stage_dist = stage_path / "dist"
                stage_dist.mkdir(parents=True, exist_ok=True)

                build_cmd.build_base = str(stage_path / "build")
                build_cmd.build_lib = stage_lib
                build_cmd.build_temp = stage_temp
                build_py_cmd.build_lib = stage_lib
                self.bdist_dir = stage_bdist
                self.dist_dir = str(stage_dist)
                self.skip_build = False

                try:
                    super().run()
                    staged_whls = sorted(stage_dist.glob("*.whl"))
                    if len(staged_whls) != 1:
                        raise RuntimeError(
                            f"Expected exactly 1 staged wheel, found {[w.name for w in staged_whls]}"
                        )
                    staged_whl = staged_whls[0]
                    _verify_built_wheel_archive(
                        staged_whl,
                        self.distribution.get_name(),
                        self.distribution.get_version(),
                    )
                    final_dist_dir.mkdir(parents=True, exist_ok=True)
                    final_whl = final_dist_dir / staged_whl.name
                    tmp_final = final_dist_dir / f".{staged_whl.name}.tmp.{os.getpid()}"
                    try:
                        shutil.copy2(staged_whl, tmp_final)
                        os.replace(tmp_final, final_whl)
                    finally:
                        tmp_final.unlink(missing_ok=True)

                    staged_str = str(staged_whl)
                    staged_resolved = staged_whl.resolve()
                    for idx in range(dist_files_before, len(self.distribution.dist_files)):
                        cmd_name, py_ver, file_path = self.distribution.dist_files[idx]
                        if file_path == staged_str or Path(file_path).resolve() == staged_resolved:
                            self.distribution.dist_files[idx] = (cmd_name, py_ver, str(final_whl))
                finally:
                    self.bdist_dir = orig_bdist_dir
                    self.dist_dir = orig_dist_dir
                    build_cmd.build_base = orig_build_base
                    build_cmd.build_lib = orig_build_lib
                    build_cmd.build_temp = orig_build_temp
                    build_py_cmd.build_lib = orig_py_build_lib

    return {"bdist_wheel": _CleanStageBdistWheel}


long_description = _build_long_description(_read_version())

setuptools.setup(
    name="PySide6-Fluent-Kit",
    version=_read_version(),
    cmdclass=_make_cmdclass(),
    keywords=(
        "pyside6, pyside6 fluent widgets, pyside6 fluent ui, pyside6-fluent-widgets, "
        "qfluentwidgets, fluent design, fluent widgets, fluentkit, qt, qt6, python gui, "
        "desktop ui, winui 3, mica, acrylic, frameless window, theme designer, echarts, "
        "vispy, drawing, data grid, qml, ai chat"
    ),
    author="liber",
    author_email="changxianglong@outlook.com",
    description=(
        "PySide6 Fluent Widgets / Fluent UI library for PySide6 (Qt 6): 131+ Fluent Design "
        "widgets, Mica/Acrylic windows, Theme Designer, ECharts, Vispy and AI chat"
    ),
    long_description=long_description,
    long_description_content_type='text/markdown',
    license="GPLv3",
    python_requires=">=3.9",
    url="https://github.com/liberalchang/PySide6-Fluent-Kit",
    packages=setuptools.find_packages(include=["fluentkit", "fluentkit.*"]),
    package_data={
        "fluentkit": [
            "py.typed",
        ],
        "fluentkit.components.chat_web": [
            "web/*.html",
            "web/*.css",
            "web/*.js",
            "web/vendor/*.js",
            "web/vendor/*.css",
            "web/vendor/katex/*.js",
            "web/vendor/katex/*.css",
            "web/vendor/katex/fonts/*",
        ],
    },
    include_package_data=True,
    install_requires=[
        "PySide6>=6.5.0",
        "PySide6-Frameless-Kit==1.0.2",
        "darkdetect",
    ],
    extras_require = {
        'full': ['scipy', 'pillow', 'colorthief', 'PySide6-Addons', 'vispy>=0.9.0', 'numpy>=1.20.0', 'PyOpenGL>=3.1.0']
    },
    classifiers=[
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'License :: OSI Approved :: GNU General Public License v3 (GPLv3)',
        'Operating System :: OS Independent',
        'Development Status :: 5 - Production/Stable',
        'Intended Audience :: Developers',
        'Topic :: Software Development :: User Interfaces',
        'Topic :: Software Development :: Libraries :: Python Modules',
        'Environment :: Win32 (MS Windows)',
        'Environment :: MacOS X',
        'Environment :: X11 Applications',
        'Natural Language :: Chinese (Simplified)',
        'Natural Language :: English',
        'Programming Language :: Python :: 3.13',
    ],
    project_urls={
        'Documentation': 'https://liberalchang.github.io/PySide6-Fluent-Kit/',
        'English Documentation': 'https://liberalchang.github.io/PySide6-Fluent-Kit/en/',
        'Source Code': 'https://github.com/liberalchang/PySide6-Fluent-Kit',
        'Bug Tracker': 'https://github.com/liberalchang/PySide6-Fluent-Kit/issues',
        'Changelog': 'https://github.com/liberalchang/PySide6-Fluent-Kit/blob/PySide6/CHANGELOG.md',
        'Releases': 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases',
    }
)
