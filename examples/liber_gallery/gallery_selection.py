# coding:utf-8
"""Pure-Python filtering, counting, sorting, and selection logic for Liber Gallery (G2).

Zero Qt dependencies and zero side effects: callers pass filter state and receive
a deterministic snapshot dict containing ``visible``, ``counts``, and ``selected``.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from . import gallery_navigation as _nav


_WS_RE = re.compile(r"\s+")
_TOKEN_SPLIT_RE = re.compile(r"[\s/(),、|&]+")
_ORIGIN_ORDER: Dict[str, int] = {
    "official": 0,
    "enhanced": 1,
    "custom": 2,
}


def _normalize_scope(value: Optional[str]) -> str:
    """Normalize ``type_id`` or ``origin`` scope values; empty/all maps to 'ALL'."""
    if value is None:
        return "ALL"
    text = str(value).strip()
    if not text or text.upper() == "ALL":
        return "ALL"
    return text


def _normalize_query(query: Optional[str]) -> str:
    """Collapse internal whitespace, strip ends, and casefold for matching."""
    if not query:
        return ""
    return _WS_RE.sub(" ", str(query).strip()).casefold()


def _display_name(item: Mapping[str, Any]) -> str:
    return str(item.get("displayName") or item.get("title") or item.get("itemId") or "")


def _is_composite(item: Mapping[str, Any]) -> bool:
    return item.get("kind") == "composite" or bool(item.get("isComposite", False))


def _item_search_parts(item: Mapping[str, Any]) -> Tuple[str, List[str], str]:
    """Return ``(display_norm, alias_norms, combined_searchable_text)``.

    Split child items (non-empty ``targetKey``) deliberately exclude the parent
    page's aggregate ``title`` and ``entryId`` so searching for one control does
    not pull in sibling controls from the same parent demo page.
    """
    display_norm = _normalize_query(_display_name(item))
    aliases_raw = item.get("aliases") or ()
    alias_norms = [_normalize_query(a) for a in aliases_raw if isinstance(a, str) and a.strip()]

    target_key = str(item.get("targetKey", "") or "")
    fields: List[str] = [display_norm, *alias_norms]

    keywords = item.get("keywords")
    if isinstance(keywords, str) and keywords.strip():
        fields.append(_normalize_query(keywords))
    elif isinstance(keywords, (list, tuple)):
        fields.extend(_normalize_query(k) for k in keywords if isinstance(k, str) and k.strip())

    for key in ("module", "importPath", "summary"):
        val = item.get(key)
        if isinstance(val, str) and val.strip():
            fields.append(_normalize_query(val))

    if target_key:
        fields.append(_normalize_query(target_key))
        fields.append(_normalize_query(target_key.replace("-", " ")))
    else:
        entry_id = item.get("entryId")
        if isinstance(entry_id, str) and entry_id.strip():
            fields.append(_normalize_query(entry_id))

    return display_norm, alias_norms, " ".join(fields)


def matches_query(item: Mapping[str, Any], query: str) -> bool:
    """Return True if ``item`` matches all whitespace-separated tokens in ``query``."""
    q_norm = _normalize_query(query)
    if not q_norm:
        return True
    tokens = q_norm.split(" ")
    _display_norm, _alias_norms, haystack = _item_search_parts(item)
    return all(token in haystack for token in tokens)


def _match_rank(item: Mapping[str, Any], q_norm: str) -> int:
    """Lower rank appears earlier when sorting search results.

    0: exact full displayName match (case-insensitive)
    1: exact class token in displayName or exact alias match
    2: prefix match on displayName or any alias
    3: general substring / multi-token match
    """
    if not q_norm:
        return 0
    display_norm, alias_norms, _haystack = _item_search_parts(item)
    if display_norm == q_norm:
        return 0
    display_tokens = {tok for tok in _TOKEN_SPLIT_RE.split(display_norm) if tok}
    if q_norm in display_tokens or q_norm in alias_norms:
        return 1
    if display_norm.startswith(q_norm) or any(a.startswith(q_norm) for a in alias_norms):
        return 2
    return 3


def sort_items(items: Sequence[Dict[str, Any]], query: str = "") -> List[Dict[str, Any]]:
    """Sort items deterministically with exact class-name priority during search.

    Default order: non-composite first, displayName (case-insensitive), origin
    (official < enhanced < custom), stable itemId.
    """
    q_norm = _normalize_query(query)

    def _key(item: Mapping[str, Any]) -> Tuple[int, int, str, int, str]:
        origin = str(item.get("origin", ""))
        return (
            _match_rank(item, q_norm),
            1 if _is_composite(item) else 0,
            _normalize_query(_display_name(item)),
            _ORIGIN_ORDER.get(origin, 99),
            str(item.get("itemId", "")),
        )

    return sorted(items, key=_key)


def select_state(
    type_id: str = "ALL",
    origin: str = "ALL",
    query: str = "",
    current_id: str = "",
    recent: Optional[Mapping[str, str]] = None,
    preferred_id: str = "",
    *,
    items: Optional[Sequence[Dict[str, Any]]] = None,
    types: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compute filtered itemIds, per-type counts, and selected itemId.

    ``counts`` is computed after applying ``origin`` and ``query`` (before
    ``type_id``) so every type pill shows how many matches exist inside it.
    Selection priority: valid ``preferred_id`` > visible ``current_id`` >
    visible ``recent[type_id]`` > first visible item > ``""``.
    """
    src_items = _nav.ITEMS if items is None else items
    src_types = _nav.TYPES if types is None else types

    norm_type = _normalize_scope(type_id)
    norm_origin = _normalize_scope(origin)
    q_norm = _normalize_query(query)

    # Filter by origin + query first so counts reflect available matches per type.
    counts: Dict[str, int] = {"ALL": 0}
    for t in src_types:
        counts[str(t["id"])] = 0

    scoped_items: List[Dict[str, Any]] = []
    for item in src_items:
        if norm_origin != "ALL" and str(item.get("origin", "")) != norm_origin:
            continue
        if q_norm and not matches_query(item, q_norm):
            continue
        scoped_items.append(item)
        counts["ALL"] += 1
        item_type = str(item.get("typeId", ""))
        if item_type in counts:
            counts[item_type] += 1
        elif item_type:
            counts[item_type] = 1

    if norm_type == "ALL":
        matched_items = scoped_items
    else:
        matched_items = [item for item in scoped_items if str(item.get("typeId", "")) == norm_type]

    ordered = sort_items(matched_items, q_norm)
    visible: List[str] = [str(item["itemId"]) for item in ordered]
    visible_set: Set[str] = set(visible)

    selected = ""
    if visible:
        recent_id = ""
        if recent is not None:
            cand = recent.get(norm_type, "")
            if isinstance(cand, str):
                recent_id = cand

        if preferred_id and preferred_id in visible_set:
            selected = preferred_id
        elif current_id and current_id in visible_set:
            selected = current_id
        elif recent_id and recent_id in visible_set:
            selected = recent_id
        else:
            selected = visible[0]

    return {
        "visible": visible,
        "counts": counts,
        "selected": selected,
    }


def resolve_entry_item(
    entry_id: str,
    visible_ids: Sequence[str],
    *,
    items: Optional[Sequence[Dict[str, Any]]] = None,
) -> str:
    """Resolve a parent ``entry_id`` to its default visible itemId by original ITEMS order."""
    if not entry_id or not visible_ids:
        return ""
    src_items = _nav.ITEMS if items is None else items
    visible_set = set(visible_ids)
    for item in src_items:
        if item.get("entryId") == entry_id and item.get("itemId") in visible_set:
            return str(item["itemId"])
    return ""


def visible_entry_ids(
    visible_ids: Sequence[str],
    *,
    items: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[str]:
    """Return deduplicated parent ``entryId``s in order of ``visible_ids``."""
    src_items = _nav.ITEMS if items is None else items
    item_to_entry = {str(item["itemId"]): str(item["entryId"]) for item in src_items}
    seen: Set[str] = set()
    result: List[str] = []
    for iid in visible_ids:
        eid = item_to_entry.get(iid)
        if eid and eid not in seen:
            seen.add(eid)
            result.append(eid)
    return result


def origin_counts(
    item_ids: Optional[Sequence[str]] = None,
    *,
    by_entry: bool = True,
    items: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, int]:
    """Count items (or unique parent entries when ``by_entry=True``) per origin."""
    src_items = _nav.ITEMS if items is None else items
    if item_ids is not None:
        id_set = set(item_ids)
        target_items = [item for item in src_items if item.get("itemId") in id_set]
    else:
        target_items = list(src_items)

    counts: Dict[str, int] = {"official": 0, "enhanced": 0, "custom": 0}
    seen_entries: Set[str] = set()
    for item in target_items:
        origin = str(item.get("origin", ""))
        if origin not in counts:
            counts[origin] = 0
        if by_entry:
            eid = str(item.get("entryId", ""))
            if eid in seen_entries:
                continue
            seen_entries.add(eid)
        counts[origin] += 1
    return counts


def next_recent(
    recent: Optional[Mapping[str, str]],
    type_id: str,
    selected_id: str,
) -> Dict[str, str]:
    """Return a new ``recent`` mapping recording ``selected_id`` under ``type_id``."""
    updated = dict(recent) if recent else {}
    if selected_id:
        updated[_normalize_scope(type_id)] = selected_id
    return updated
