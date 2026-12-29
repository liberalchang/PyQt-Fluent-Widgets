import ast
from pathlib import Path
import posixpath
import re
from typing import Tuple
from urllib.parse import quote, unquote

import setuptools

REPO_ROOT = Path(__file__).resolve().parent
GITHUB_REPO_URL = "https://github.com/liberalchang/PyQt-Fluent-Widgets"
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})")


def _read_version() -> str:
    """Read package version statically without importing qfluentwidgets or Qt."""
    version_file = Path(__file__).resolve().parent / 'qfluentwidgets' / '_version.py'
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


_VERSION = _read_version()
long_description = _build_long_description(_VERSION)

setuptools.setup(
    name="PySide6-Fluent-Widgets-Liber",
    version=_VERSION,
    keywords="pyside6 fluent widgets",
    author="liber",
    author_email="changxianglong@outlook.com",
    description="A fluent design widgets library based on PySide6 (liber fork)",
    long_description=long_description,
    long_description_content_type='text/markdown',
    license="GPLv3",
    python_requires=">=3.9",
    url="https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6",
    packages=setuptools.find_packages(),
    package_data={
        "qfluentwidgets": [
            "py.typed",
        ],
        "qfluentwidgets.components.chat_web": [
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
        "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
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
        'Operating System :: OS Independent'
    ],
    project_urls={
        'Documentation': 'https://liberalchang.github.io/PyQt-Fluent-Widgets/',
        'Source Code': 'https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6',
        'Bug Tracker': 'https://github.com/liberalchang/PyQt-Fluent-Widgets/issues',
    }
)
