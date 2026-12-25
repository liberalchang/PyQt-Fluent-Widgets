# coding:utf-8
"""Incremental streaming Markdown parser with block cache and lazy syntax highlighting.

Pure Python (no Qt or external dependencies). Raw message text is always kept as
the single source of truth for copying.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import html
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple


class MarkdownBlockKind(Enum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    CODE_FENCE = "code_fence"
    LIST = "list"
    QUOTE = "quote"
    THEMATIC_BREAK = "thematic_break"
    TABLE = "table"


@dataclass
class MarkdownBlock:
    """Single parsed Markdown block."""

    kind: MarkdownBlockKind
    rawText: str
    html: str = ""
    language: str = ""
    closed: bool = True
    level: int = 0
    key: str = ""


_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_HR_RE = re.compile(r"^\s*(?:[-*_]\s*){3,}$")
_UL_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
_OL_RE = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
_QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")

_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*([^\n*]+?)\*\*|__([^\n_]+?)__")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^\n*]+?)\*(?!\*)|(?<!_)_([^\n_]+?)_(?!_)")
_CITATION_RE = re.compile(r"\[(\d+)\]")

_PY_KEYWORDS = frozenset({
    "False", "None", "True", "and", "as", "assert", "async", "await",
    "break", "class", "continue", "def", "del", "elif", "else", "except",
    "finally", "for", "from", "global", "if", "import", "in", "is",
    "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
    "while", "with", "yield",
})

_JS_KEYWORDS = frozenset({
    "async", "await", "break", "case", "catch", "class", "const", "continue",
    "default", "else", "export", "extends", "false", "finally", "for",
    "function", "if", "import", "in", "let", "new", "null", "of", "return",
    "switch", "this", "throw", "true", "try", "typeof", "undefined", "var",
    "while",
})

_CODE_TOKEN_RE = re.compile(
    r"(?P<comment>#[^\n]*|//[^\n]*)"
    r"|(?P<string>\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
    r"|(?P<ident>\b[A-Za-z_][A-Za-z0-9_]*\b)"
)


def highlightCodeToHtml(code: str, language: str = "plaintext", *, dark: bool = False) -> str:
    """Return escaped HTML with lightweight syntax highlighting.

    Designed to be called lazily only for blocks visible inside the viewport.
    Never mutates ``code`` (the copy source of truth).
    """
    lang = (language or "plaintext").strip().lower()
    if lang in ("diff", "patch"):
        add_c = "#89d185" if dark else "#116329"
        del_c = "#f48771" if dark else "#a40e26"
        hunk_c = "#569cd6" if dark else "#0550ae"
        out_lines = []
        for ln in code.split("\n"):
            esc = html.escape(ln)
            if ln.startswith("@@"):
                out_lines.append(f"<span style='color:{hunk_c};font-weight:600;'>{esc}</span>")
            elif ln.startswith("+") and not ln.startswith("+++"):
                out_lines.append(f"<span style='color:{add_c};'>{esc}</span>")
            elif ln.startswith("-") and not ln.startswith("---"):
                out_lines.append(f"<span style='color:{del_c};'>{esc}</span>")
            else:
                out_lines.append(esc)
        return "\n".join(out_lines)

    if lang in ("python", "py"):
        kw_set = _PY_KEYWORDS
    elif lang in ("js", "javascript", "ts", "typescript"):
        kw_set = _JS_KEYWORDS
    elif lang in ("json",):
        kw_set = frozenset({"true", "false", "null"})
    else:
        return html.escape(code)

    kw_c = "#569cd6" if dark else "#005cc5"
    str_c = "#ce9178" if dark else "#a31515"
    cmt_c = "#6a9955" if dark else "#008000"
    num_c = "#b5cea8" if dark else "#098658"

    parts: List[str] = []
    pos = 0
    for m in _CODE_TOKEN_RE.finditer(code):
        if m.start() > pos:
            parts.append(html.escape(code[pos:m.start()]))
        tok = m.group(0)
        esc = html.escape(tok)
        if m.group("comment") is not None:
            parts.append(f"<span style='color:{cmt_c};'>{esc}</span>")
        elif m.group("string") is not None:
            parts.append(f"<span style='color:{str_c};'>{esc}</span>")
        elif m.group("number") is not None:
            parts.append(f"<span style='color:{num_c};'>{esc}</span>")
        elif tok in kw_set:
            parts.append(f"<span style='color:{kw_c};font-weight:600;'>{esc}</span>")
        else:
            parts.append(esc)
        pos = m.end()
    if pos < len(code):
        parts.append(html.escape(code[pos:]))
    return "".join(parts)


def renderInlineMarkdown(
    text: str,
    *,
    citationIndices: Set[int] = frozenset(),
    accentColor: str = "#0067c0",
    codeBg: str = "rgba(127,127,127,0.14)",
) -> str:
    """Escape text and render inline code, bold, italic, links, and ``[N]`` citation anchors."""
    code_slots: List[str] = []

    def _stash_code(match: re.Match) -> str:
        idx = len(code_slots)
        inner = html.escape(match.group(1))
        code_slots.append(
            f"<code style='background-color:{codeBg};padding:1px 4px;border-radius:3px;"
            f"font-family:Consolas,Cascadia Code,monospace;'>{inner}</code>"
        )
        return f"\x00CODE{idx}\x00"

    working = _INLINE_CODE_RE.sub(_stash_code, text)
    escaped = html.escape(working)

    def _repl_link(match: re.Match) -> str:
        label = match.group(1)
        href = match.group(2)
        return (
            f"<a href='{href}' style='color:{accentColor};text-decoration:none;'>"
            f"{label}</a>"
        )

    escaped = _LINK_RE.sub(_repl_link, escaped)
    escaped = _BOLD_RE.sub(lambda m: f"<b>{m.group(1) or m.group(2)}</b>", escaped)
    escaped = _ITALIC_RE.sub(lambda m: f"<i>{m.group(1) or m.group(2)}</i>", escaped)

    if citationIndices:
        def _repl_cite(match: re.Match) -> str:
            idx = int(match.group(1))
            if idx in citationIndices:
                return (
                    f"<a href='cite:{idx}' style='color:{accentColor};"
                    f"text-decoration:none;font-weight:600;'>[{idx}]</a>"
                )
            return match.group(0)

        escaped = _CITATION_RE.sub(_repl_cite, escaped)

    for idx, snippet in enumerate(code_slots):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def _splitMarkdownBlocks(text: str) -> List[Tuple[MarkdownBlockKind, str, str, bool, int]]:
    """Split Markdown text into structural blocks preserving exact raw content.

    Returns list of ``(kind, rawText, language, closed, level)``.
    Unclosed fenced code blocks stay as a mutable trailing block so streaming
    appends work smoothly without breaking earlier cached blocks.
    """
    if not text:
        return []
    lines = text.splitlines(keepends=True)
    n = len(lines)
    i = 0
    out: List[Tuple[MarkdownBlockKind, str, str, bool, int]] = []

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # 1. Fenced code block (``` or ~~~)
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)
            marker_char = marker[0]
            marker_len = len(marker)
            info = fm.group(2).strip()
            lang = info.split()[0] if info else "plaintext"
            i += 1
            code_lines: List[str] = []
            closed = False
            while i < n:
                cur = lines[i]
                cm = _FENCE_RE.match(cur)
                if cm and cm.group(1)[0] == marker_char and len(cm.group(1)) >= marker_len and not cm.group(2).strip():
                    closed = True
                    i += 1
                    break
                code_lines.append(cur)
                i += 1
            raw_code = "".join(code_lines)
            # Strip only the single trailing newline before the closing fence (keep all indentation)
            if closed and raw_code.endswith("\r\n"):
                raw_code = raw_code[:-2]
            elif closed and raw_code.endswith("\n"):
                raw_code = raw_code[:-1]
            out.append((MarkdownBlockKind.CODE_FENCE, raw_code, lang, closed, 0))
            continue

        # 2. Heading
        hm = _HEADING_RE.match(line.rstrip("\r\n"))
        if hm:
            lvl = len(hm.group(1))
            out.append((MarkdownBlockKind.HEADING, hm.group(2), "", True, lvl))
            i += 1
            continue

        # 3. Horizontal rule
        if _HR_RE.match(stripped):
            out.append((MarkdownBlockKind.THEMATIC_BREAK, stripped, "", True, 0))
            i += 1
            continue

        # 4. Table (header + separator row)
        if "|" in line and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
            tbl_lines = [line.rstrip("\r\n"), lines[i + 1].rstrip("\r\n")]
            i += 2
            while i < n and "|" in lines[i] and lines[i].strip():
                tbl_lines.append(lines[i].rstrip("\r\n"))
                i += 1
            out.append((MarkdownBlockKind.TABLE, "\n".join(tbl_lines), "", True, 0))
            continue

        # 5. Blockquote
        if _QUOTE_RE.match(line):
            q_lines = []
            while i < n and _QUOTE_RE.match(lines[i]):
                qm = _QUOTE_RE.match(lines[i])
                q_lines.append(qm.group(1).rstrip("\r\n") if qm else lines[i].rstrip("\r\n"))
                i += 1
            out.append((MarkdownBlockKind.QUOTE, "\n".join(q_lines), "", True, 0))
            continue

        # 6. List (ordered or unordered)
        if _UL_RE.match(line) or _OL_RE.match(line):
            l_lines = []
            while i < n and (_UL_RE.match(lines[i]) or _OL_RE.match(lines[i])):
                l_lines.append(lines[i].rstrip("\r\n"))
                i += 1
            out.append((MarkdownBlockKind.LIST, "\n".join(l_lines), "", True, 0))
            continue

        # 7. Paragraph (consume until blank line or next block opener)
        p_lines = [line.rstrip("\r\n")]
        i += 1
        while i < n:
            nxt = lines[i]
            if not nxt.strip():
                break
            if (
                _FENCE_RE.match(nxt)
                or _HEADING_RE.match(nxt.rstrip("\r\n"))
                or _HR_RE.match(nxt.strip())
                or _QUOTE_RE.match(nxt)
                or _UL_RE.match(nxt)
                or _OL_RE.match(nxt)
            ):
                break
            p_lines.append(nxt.rstrip("\r\n"))
            i += 1
        out.append((MarkdownBlockKind.PARAGRAPH, "\n".join(p_lines), "", True, 0))

    return out


class StreamingMarkdownParser:
    """Incremental Markdown parser that caches completed blocks during streaming.

    Call ``parse(text)`` on streaming updates to reuse cached completed blocks,
    and ``finalize(text)`` when a response finishes for a full reconciliation pass.
    """

    def __init__(self, *, maxCacheEntries: int = 512):
        self._maxCacheEntries = max(16, int(maxCacheEntries))
        self._cache: Dict[Tuple[str, str, str, int, Tuple[int, ...], str, bool], MarkdownBlock] = {}
        self._lastRawText: str = ""
        self._cacheHits = 0
        self._cacheMisses = 0

    def rawText(self) -> str:
        """Single source of truth for copying."""
        return self._lastRawText

    def clearCache(self) -> None:
        self._cache.clear()
        self._cacheHits = 0
        self._cacheMisses = 0

    def cacheStats(self) -> Dict[str, int]:
        return {
            "hits": self._cacheHits,
            "misses": self._cacheMisses,
            "entries": len(self._cache),
        }

    def parse(
        self,
        text: str,
        *,
        citationIndices: Sequence[int] = (),
        accentColor: str = "#0067c0",
        dark: bool = False,
        highlightCode: bool = False,
    ) -> List[MarkdownBlock]:
        """Parse ``text`` incrementally, caching all completed non-trailing blocks."""
        self._lastRawText = "" if text is None else str(text)
        cite_tuple = tuple(sorted(set(int(i) for i in citationIndices)))
        cite_set = set(cite_tuple)
        raw_blocks = _splitMarkdownBlocks(self._lastRawText)
        total = len(raw_blocks)
        result: List[MarkdownBlock] = []

        for idx, (kind, raw, lang, closed, level) in enumerate(raw_blocks):
            is_tail = (idx == total - 1)
            can_cache = closed and not is_tail
            cache_key = (kind.value, raw, lang, level, cite_tuple, accentColor, bool(dark and highlightCode))
            if can_cache and cache_key in self._cache:
                self._cacheHits += 1
                result.append(self._cache[cache_key])
                continue

            self._cacheMisses += 1
            rendered = self._renderBlockHtml(
                kind,
                raw,
                lang,
                level,
                cite_set,
                accentColor,
                dark=dark,
                highlightCode=highlightCode,
            )
            block = MarkdownBlock(
                kind=kind,
                rawText=raw,
                html=rendered,
                language=lang,
                closed=closed,
                level=level,
                key=f"{idx}:{kind.value}:{lang}",
            )
            if can_cache:
                if len(self._cache) >= self._maxCacheEntries:
                    oldest = next(iter(self._cache))
                    self._cache.pop(oldest, None)
                self._cache[cache_key] = block
            result.append(block)
        return result

    def finalize(
        self,
        text: str,
        *,
        citationIndices: Sequence[int] = (),
        accentColor: str = "#0067c0",
        dark: bool = False,
        highlightCode: bool = True,
    ) -> List[MarkdownBlock]:
        """Perform a complete end-of-stream reconciliation parse."""
        self._lastRawText = "" if text is None else str(text)
        cite_set = set(int(i) for i in citationIndices)
        raw_blocks = _splitMarkdownBlocks(self._lastRawText)
        result: List[MarkdownBlock] = []
        for idx, (kind, raw, lang, closed, level) in enumerate(raw_blocks):
            rendered = self._renderBlockHtml(
                kind,
                raw,
                lang,
                level,
                cite_set,
                accentColor,
                dark=dark,
                highlightCode=highlightCode,
            )
            result.append(
                MarkdownBlock(
                    kind=kind,
                    rawText=raw,
                    html=rendered,
                    language=lang,
                    closed=closed,
                    level=level,
                    key=f"final:{idx}:{kind.value}:{lang}",
                )
            )
        return result

    def _renderBlockHtml(
        self,
        kind: MarkdownBlockKind,
        raw: str,
        lang: str,
        level: int,
        cite_set: Set[int],
        accentColor: str,
        *,
        dark: bool = False,
        highlightCode: bool = False,
    ) -> str:
        code_bg = "rgba(255,255,255,0.08)" if dark else "rgba(0,0,0,0.06)"
        if kind == MarkdownBlockKind.HEADING:
            inner = renderInlineMarkdown(raw, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
            sizes = {1: 18, 2: 16, 3: 15, 4: 14, 5: 13, 6: 12}
            px = sizes.get(level, 14)
            return f"<div style='font-size:{px}px;font-weight:600;margin:4px 0;'>{inner}</div>"

        if kind == MarkdownBlockKind.THEMATIC_BREAK:
            border = "rgba(255,255,255,0.18)" if dark else "rgba(0,0,0,0.14)"
            return f"<hr style='border:none;border-top:1px solid {border};margin:6px 0;'/>"

        if kind == MarkdownBlockKind.QUOTE:
            lines = [
                renderInlineMarkdown(ln, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
                for ln in raw.split("\n")
            ]
            return (
                f"<div style='border-left:3px solid {accentColor};padding-left:8px;margin:4px 0;'>"
                f"{'<br>'.join(lines)}</div>"
            )

        if kind == MarkdownBlockKind.LIST:
            items = []
            for ln in raw.split("\n"):
                um = _UL_RE.match(ln)
                om = _OL_RE.match(ln)
                if um:
                    body = renderInlineMarkdown(um.group(1), citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
                    items.append(f"<li>{body}</li>")
                elif om:
                    body = renderInlineMarkdown(om.group(2), citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
                    items.append(f"<li>{body}</li>")
                else:
                    body = renderInlineMarkdown(ln, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
                    items.append(f"<li>{body}</li>")
            tag = "ol" if _OL_RE.match(raw.split("\n")[0]) else "ul"
            return f"<{tag} style='margin:4px 0 4px 18px;padding:0;'>{''.join(items)}</{tag}>"

        if kind == MarkdownBlockKind.TABLE:
            rows = raw.split("\n")
            header_cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
            border = "rgba(255,255,255,0.2)" if dark else "rgba(0,0,0,0.15)"
            th_html = "".join(
                f"<th style='border:1px solid {border};padding:3px 6px;font-weight:600;'>"
                f"{renderInlineMarkdown(c, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)}</th>"
                for c in header_cells
            )
            body_rows = []
            for r in rows[2:]:
                cells = [c.strip() for c in r.strip().strip("|").split("|")]
                tds = "".join(
                    f"<td style='border:1px solid {border};padding:3px 6px;'>"
                    f"{renderInlineMarkdown(c, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)}</td>"
                    for c in cells
                )
                body_rows.append(f"<tr>{tds}</tr>")
            return (
                f"<table cellspacing='0' style='border-collapse:collapse;margin:4px 0;'>"
                f"<tr>{th_html}</tr>{''.join(body_rows)}</table>"
            )

        if kind == MarkdownBlockKind.CODE_FENCE:
            body = highlightCodeToHtml(raw, lang, dark=dark) if highlightCode else html.escape(raw)
            return (
                f"<pre style='background-color:{code_bg};padding:8px;border-radius:6px;"
                f"font-family:Consolas,Cascadia Code,monospace;white-space:pre;'>{body}</pre>"
            )

        # Paragraph
        inner = "<br>".join(
            renderInlineMarkdown(ln, citationIndices=cite_set, accentColor=accentColor, codeBg=code_bg)
            for ln in raw.split("\n")
        )
        return f"<div style='margin:2px 0;'>{inner}</div>"

    def renderHtml(
        self,
        text: str,
        *,
        citationIndices: Sequence[int] = (),
        accentColor: str = "#0067c0",
        dark: bool = False,
        highlightCode: bool = False,
        final: bool = False,
    ) -> str:
        blocks = (
            self.finalize(text, citationIndices=citationIndices, accentColor=accentColor, dark=dark, highlightCode=highlightCode)
            if final
            else self.parse(text, citationIndices=citationIndices, accentColor=accentColor, dark=dark, highlightCode=highlightCode)
        )
        return "".join(b.html for b in blocks)
