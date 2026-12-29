# coding:utf-8
"""Check Markdown relative links strictly against Git-tracked files.

Prevents releasing documentation that references untracked local files,
missing files, or machine-local absolute paths (``file://``, ``cci:``,
Windows drive paths, or POSIX absolute paths).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parents[1]

# Known upstream legacy docs with historic missing images/links.
# Always checked strictly when --include-upstream-legacy is passed.
UPSTREAM_LEGACY_FILES: Set[str] = {
    "docs/README_zh.md",
}
UPSTREAM_LEGACY_PREFIXES: Tuple[str, ...] = (
    "docs/source/",
    "docs/其它/",
)

IGNORED_SCHEMES: Tuple[str, ...] = (
    "http://",
    "https://",
    "mailto:",
    "data:",
    "tel:",
    "javascript:",
)

LOCAL_ABSOLUTE_PREFIXES: Tuple[str, ...] = (
    "file://",
    "cci:",
)

_WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_REF_DEF_RE = re.compile(r"^[ \t]{0,3}\[[^\]\r\n]+\]:[ \t]*(.+?)[ \t]*$")


def _is_upstream_legacy(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    if norm in UPSTREAM_LEGACY_FILES:
        return True
    return any(norm.startswith(prefix) for prefix in UPSTREAM_LEGACY_PREFIXES)


def _strip_inline_code(line: str) -> str:
    """Replace inline code spans with spaces while preserving line layout."""
    out: List[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "`":
            run = 1
            while i + run < n and line[i + run] == "`":
                run += 1
            close = line.find("`" * run, i + run)
            if close != -1:
                out.append(" " * (close + run - i))
                i = close + run
                continue
            out.append(line[i : i + run])
            i += run
            continue
        out.append(line[i])
        i += 1
    return "".join(out)


def _parse_link_destination(text: str, start: int) -> Optional[Tuple[str, int]]:
    """Parse the destination inside Markdown ``(...)`` starting just after ``(``.

    Supports angle-bracketed destinations, balanced parentheses, and optional
    titles separated by whitespace.
    """
    n = len(text)
    i = start
    while i < n and text[i] in (" ", "\t"):
        i += 1
    if i >= n or text[i] == ")":
        return None

    if text[i] == "<":
        end_angle = text.find(">", i + 1)
        if end_angle == -1:
            return None
        dest = text[i + 1 : end_angle].strip()
        j = end_angle + 1
        while j < n and text[j] != ")":
            j += 1
        if j >= n:
            return None
        return dest, j + 1

    depth = 0
    j = i
    dest_end: Optional[int] = None
    while j < n:
        ch = text[j]
        if ch == "\\" and j + 1 < n:
            j += 2
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                dest_end = j
                break
            depth -= 1
        elif ch in (" ", "\t") and depth == 0:
            dest_end = j
            break
        j += 1

    if dest_end is None:
        return None
    dest = text[i:dest_end].strip()

    # If stopped at whitespace, advance to closing ')'.
    if j < n and text[j] != ")":
        in_quote: Optional[str] = None
        while j < n:
            ch = text[j]
            if ch == "\\" and j + 1 < n:
                j += 2
                continue
            if in_quote:
                if ch == in_quote:
                    in_quote = None
            elif ch in ('"', "'"):
                in_quote = ch
            elif ch == ")":
                break
            j += 1
        if j >= n:
            return None

    # Unescape common Markdown backslash escapes in destination.
    dest = re.sub(r"\\([()\\ \[\]])", r"\1", dest)
    return dest, j + 1


def _find_matching_bracket(text: str, open_idx: int) -> int:
    """Find matching ``]`` for ``[`` at ``open_idx`` allowing nested brackets."""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def extract_markdown_links(content: str) -> List[Tuple[int, str]]:
    """Extract ``(line_number, target)`` pairs outside code fences and inline code."""
    results: List[Tuple[int, str]] = []
    fence_char: Optional[str] = None
    fence_len = 0

    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        fence_match = _FENCE_OPEN_RE.match(raw_line)
        if fence_char is not None:
            if fence_match:
                marker = fence_match.group(1)
                if marker[0] == fence_char and len(marker) >= fence_len:
                    rest = raw_line[fence_match.end() :].strip()
                    if not rest:
                        fence_char = None
                        fence_len = 0
            continue

        if fence_match:
            marker = fence_match.group(1)
            # Backtick info strings cannot contain backticks.
            info = raw_line[fence_match.end() :]
            if marker[0] == "~" or "`" not in info:
                fence_char = marker[0]
                fence_len = len(marker)
                continue

        line = _strip_inline_code(raw_line)

        # Reference link definitions: [label]: destination "title"
        ref_match = _REF_DEF_RE.match(line)
        if ref_match:
            rhs = ref_match.group(1).strip()
            if rhs.startswith("<"):
                end_angle = rhs.find(">", 1)
                if end_angle != -1:
                    dest = rhs[1:end_angle].strip()
                    if dest:
                        results.append((line_no, dest))
                continue
            dest = rhs.split(None, 1)[0].strip()
            if dest:
                results.append((line_no, dest))
            continue

        # Inline links and images: [text](dest) or ![alt](dest)
        i = 0
        n = len(line)
        while i < n:
            if line[i] == "\\" and i + 1 < n:
                i += 2
                continue
            if line[i] == "[":
                close_bracket = _find_matching_bracket(line, i)
                if close_bracket != -1 and close_bracket + 1 < n and line[close_bracket + 1] == "(":
                    parsed = _parse_link_destination(line, close_bracket + 2)
                    if parsed is not None:
                        dest, next_i = parsed
                        results.append((line_no, dest))
                        # Also scan inside the label in case of linked images: [![alt](img)](link)
                        inner = line[i + 1 : close_bracket]
                        if "](" in inner:
                            for _, inner_dest in extract_markdown_links(inner):
                                results.append((line_no, inner_dest))
                        i = next_i
                        continue
            i += 1

    return results


def _run_git(repo_root: Path, args: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _list_tracked_files(repo_root: Path, git_ref: Optional[str]) -> List[str]:
    if git_ref:
        proc = _run_git(repo_root, ["ls-tree", "-r", "--name-only", git_ref])
    else:
        proc = _run_git(repo_root, ["ls-files"])
    return [line.replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]


def _read_markdown_content(repo_root: Path, rel_path: str, git_ref: Optional[str]) -> str:
    if git_ref:
        proc = _run_git(repo_root, ["show", f"{git_ref}:{rel_path}"])
        return proc.stdout
    return (repo_root / rel_path).read_text(encoding="utf-8", errors="replace")


def _build_tracked_dirs(tracked_files: Iterable[str]) -> Set[str]:
    dirs: Set[str] = set()
    for rel in tracked_files:
        parts = rel.split("/")
        for i in range(1, len(parts)):
            dirs.add("/".join(parts[:i]))
    return dirs


def _normalize_include_paths(repo_root: Path, paths: Sequence[str]) -> List[str]:
    root_resolved = repo_root.resolve()
    normalized: List[str] = []
    for raw in paths:
        if not raw:
            continue
        p = Path(raw)
        if not p.is_absolute():
            candidate = (root_resolved / p).resolve()
        else:
            candidate = p.resolve()
        try:
            rel = candidate.relative_to(root_resolved).as_posix()
        except ValueError:
            rel = raw.replace("\\", "/").lstrip("./")
        normalized.append(rel)
    return normalized


def _classify_link(
    source_rel: str,
    target: str,
    *,
    repo_root: Path,
    tracked_files: Set[str],
    tracked_dirs: Set[str],
    check_disk: bool,
) -> Optional[Dict[str, str]]:
    """Return an issue dict if ``target`` is invalid, else ``None``."""
    stripped = target.strip()
    if not stripped or stripped.startswith("#"):
        return None

    lower = stripped.lower()
    if lower.startswith(IGNORED_SCHEMES):
        return None

    if lower.startswith(LOCAL_ABSOLUTE_PREFIXES) or _WINDOWS_ABS_RE.match(stripped):
        return {
            "source": source_rel,
            "target": stripped,
            "reason": "local_absolute_link",
        }

    # POSIX absolute path (single leading slash, excluding protocol-relative //)
    if stripped.startswith("/") and not stripped.startswith("//"):
        return {
            "source": source_rel,
            "target": stripped,
            "reason": "local_absolute_link",
        }

    if stripped.startswith("//"):
        return None

    # Strip fragment and query before decoding percent-escapes.
    path_part = stripped.split("#", 1)[0].split("?", 1)[0]
    if not path_part:
        return None

    decoded = unquote(path_part).replace("\\", "/")
    if _WINDOWS_ABS_RE.match(decoded) or decoded.startswith("/"):
        return {
            "source": source_rel,
            "target": stripped,
            "reason": "local_absolute_link",
        }

    parent_dir = posixpath.dirname(source_rel)
    joined = posixpath.join(parent_dir, decoded) if parent_dir else decoded
    resolved_rel = posixpath.normpath(joined)

    if resolved_rel == ".." or resolved_rel.startswith("../"):
        return {
            "source": source_rel,
            "target": stripped,
            "reason": "outside_repo",
            "resolved": resolved_rel,
        }

    if resolved_rel == ".":
        return None

    resolved_clean = resolved_rel.rstrip("/")
    if resolved_clean in tracked_files or resolved_clean in tracked_dirs:
        return None

    if check_disk and (repo_root / resolved_clean).exists():
        reason = "untracked_on_disk"
    else:
        reason = "missing"

    return {
        "source": source_rel,
        "target": stripped,
        "reason": reason,
        "resolved": resolved_clean,
    }


def check_clean_checkout_links(
    repo_root: Optional[Path] = None,
    *,
    git_ref: Optional[str] = None,
    include_untracked_new: Optional[Sequence[str]] = None,
    include_upstream_legacy: bool = False,
) -> Dict[str, Any]:
    """Validate relative links in tracked Markdown files against the Git tracked tree."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    tracked_list = _list_tracked_files(root, git_ref)
    tracked_files: Set[str] = set(tracked_list)

    extra_md_files: List[str] = []
    if include_untracked_new and not git_ref:
        for rel in _normalize_include_paths(root, include_untracked_new):
            if (root / rel).is_file():
                tracked_files.add(rel)
                if rel.lower().endswith(".md"):
                    extra_md_files.append(rel)

    tracked_dirs = _build_tracked_dirs(tracked_files)

    md_candidates = sorted(
        {p for p in tracked_list if p.lower().endswith(".md")} | set(extra_md_files)
    )
    checked_md = [
        p for p in md_candidates if include_upstream_legacy or not _is_upstream_legacy(p)
    ]

    issues: List[Dict[str, Any]] = []
    checked_links = 0
    check_disk = git_ref is None

    for rel_md in checked_md:
        content = _read_markdown_content(root, rel_md, git_ref)
        for line_no, target in extract_markdown_links(content):
            checked_links += 1
            issue = _classify_link(
                rel_md,
                target,
                repo_root=root,
                tracked_files=tracked_files,
                tracked_dirs=tracked_dirs,
                check_disk=check_disk,
            )
            if issue is not None:
                issue["line"] = line_no
                issues.append(issue)

    mode = f"git-ref:{git_ref}" if git_ref else "index"
    return {
        "ok": len(issues) == 0,
        "mode": mode,
        "checkedFiles": len(checked_md),
        "checkedLinks": checked_links,
        "issueCount": len(issues),
        "issues": issues,
    }


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check Markdown relative links strictly against Git-tracked files."
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="Path to the Git repository root (default: current repository).",
    )
    parser.add_argument(
        "--git-ref",
        default=None,
        help="Validate tracked files strictly at a Git ref via ls-tree/show.",
    )
    parser.add_argument(
        "--include-untracked-new",
        nargs="*",
        default=None,
        help="Optional new local file paths to include when validating before git add.",
    )
    parser.add_argument(
        "--include-upstream-legacy",
        action="store_true",
        default=False,
        help="Also scan historic upstream legacy docs (docs/README_zh.md, docs/source/**, docs/其它/**).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to write the JSON report.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    report = check_clean_checkout_links(
        Path(args.repo_root),
        git_ref=args.git_ref,
        include_untracked_new=args.include_untracked_new,
        include_upstream_legacy=bool(args.include_upstream_legacy),
    )
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8", newline="\n")
    print(payload)
    return 0 if report["issueCount"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
