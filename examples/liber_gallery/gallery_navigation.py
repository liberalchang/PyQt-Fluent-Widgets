# coding:utf-8
"""Pure-Python functional navigation index for Liber Gallery (G1).

Builds ordered control-level navigation items from ``catalog.ALL_ENTRIES``,
``dev_metadata`` functional type mappings, and optional split specs exported by
``official_items.SPECS`` / ``custom_items.SPECS``.

This module MUST stay pure Python: no Qt, NumPy, Vispy, WebEngine, git calls,
or filesystem scanning at import time.
"""

from __future__ import annotations

import ast
import importlib
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import dev_metadata
from .catalog import ALL_ENTRIES


# Public taxonomy constants reused directly from dev_metadata.
TYPES: List[Dict[str, str]] = dev_metadata.FUNCTIONAL_TYPES
TYPE_MAP: Dict[str, Dict[str, str]] = dev_metadata.FUNCTIONAL_TYPE_MAP
VALID_TYPE_IDS = dev_metadata.VALID_TYPE_IDS
VALID_ORIGINS = dev_metadata.VALID_ORIGINS
VALID_KINDS = dev_metadata.VALID_KINDS

ORIGIN_LABELS: Dict[str, str] = {
    "ALL": "全部来源",
    "official": "官方",
    "enhanced": "增强",
    "custom": "二开",
}

_TARGET_KEY_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_ENTRY_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

_REQUIRED_CHILD_NONEMPTY_STR_FIELDS: Tuple[str, ...] = (
    "displayName",
    "code",
    "summary",
    "module",
    "importPath",
    "signature",
)
_REQUIRED_CHILD_STR_FIELDS: Tuple[str, ...] = ("methods", "signals")
_OPTIONAL_CHILD_STR_FIELDS: Tuple[str, ...] = ("keywords", "extraDep", "snippetKey")

_SUPPLEMENT_ENTRY_ID = "official-supplement"
_OFFICIAL_SPECS_MODULE = "official_items"
_CUSTOM_SPECS_MODULE = "custom_items"


def _load_optional_specs(module_name: str) -> Dict[str, List[Dict[str, Any]]]:
    """Load ``SPECS`` from a sibling module if it exists.

    Only swallows ``ModuleNotFoundError`` for the exact missing sibling module;
    any import error, syntax error, or invalid ``SPECS`` inside the module
    propagates immediately.
    """
    pkg = __package__ or "examples.liber_gallery"
    full_name = f"{pkg}.{module_name}"
    try:
        module = importlib.import_module(f".{module_name}", pkg)
    except ModuleNotFoundError as exc:
        if exc.name in (full_name, module_name):
            return {}
        raise

    specs = getattr(module, "SPECS", None)
    if not isinstance(specs, dict):
        raise TypeError(f"{full_name}.SPECS must be a dict[str, list[dict]], got {type(specs).__name__}")
    return specs


def _code_syntax_errors(code: str, label: str, *, require_import: bool = True) -> List[str]:
    """Parse Python code snippet and optionally verify it contains an import statement."""
    if not isinstance(code, str) or not code.strip():
        return [f"{label}: 'code' must be a non-empty string"]
    try:
        tree = ast.parse(code, filename=f"<{label}>")
    except SyntaxError as exc:
        return [f"{label}: code syntax error at line {exc.lineno}: {exc.msg}"]
    if require_import and not any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(tree)):
        return [f"{label}: 'code' must contain at least one import statement"]
    return []


def _validate_aliases(value: Any, label: str) -> List[str]:
    if not isinstance(value, list) or not all(isinstance(a, str) for a in value):
        return [f"{label}: 'aliases' must be a list[str]"]
    return []


def _merge_specs(
    entries_by_id: Mapping[str, Mapping[str, Any]],
    official_specs: Optional[Mapping[str, Any]],
    custom_specs: Optional[Mapping[str, Any]],
) -> Tuple[Dict[str, List[Dict[str, Any]]], List[str]]:
    """Validate ownership/shape of official and custom SPECS and combine them."""
    errors: List[str] = []
    combined: Dict[str, List[Dict[str, Any]]] = {}

    sources = (
        (_OFFICIAL_SPECS_MODULE, official_specs, True),
        (_CUSTOM_SPECS_MODULE, custom_specs, False),
    )

    for source_name, raw_specs, expect_official in sources:
        if raw_specs is None:
            continue
        if not isinstance(raw_specs, Mapping):
            errors.append(f"{source_name}.SPECS must be a dict[str, list[dict]]")
            continue

        for entry_id, spec_list in raw_specs.items():
            if not isinstance(entry_id, str) or entry_id not in entries_by_id:
                errors.append(f"{source_name}.SPECS: unknown entryId {entry_id!r}")
                continue
            parent_origin = str(entries_by_id[entry_id].get("origin", ""))
            is_official = parent_origin == "official"
            if expect_official and not is_official:
                errors.append(
                    f"{source_name}.SPECS[{entry_id!r}]: non-official entry (origin={parent_origin!r}) belongs in custom_items.py"
                )
            elif not expect_official and is_official:
                errors.append(
                    f"{source_name}.SPECS[{entry_id!r}]: official entry belongs in official_items.py"
                )
            if entry_id in combined:
                errors.append(f"duplicate SPECS key across official_items/custom_items: {entry_id!r}")
                continue
            if not isinstance(spec_list, list) or not spec_list:
                errors.append(f"{source_name}.SPECS[{entry_id!r}]: must be a non-empty list[dict]")
                continue
            combined[entry_id] = spec_list

    return combined, errors


def _build_single_item(
    entry: Mapping[str, Any],
    base_type_id: str,
    base_kind: str,
    base_aliases: Sequence[str],
    *,
    override_spec: Optional[Mapping[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Build an item reusing parent entry identity/factory (targetKey == '')."""
    eid = str(entry["id"])
    origin = str(entry.get("origin", ""))
    label = f"item {eid}"
    errors: List[str] = []

    item: Dict[str, Any] = dict(entry)
    if override_spec is not None:
        if "origin" in override_spec and override_spec["origin"] != origin:
            errors.append(f"{label}: cannot override parent origin {origin!r} with {override_spec['origin']!r}")
        if "entryId" in override_spec and override_spec["entryId"] != eid:
            errors.append(f"{label}: mismatched entryId {override_spec['entryId']!r}")
        if "id" in override_spec and override_spec["id"] != eid:
            errors.append(f"{label}: cannot override parent id {eid!r} with {override_spec['id']!r}")
        if "itemId" in override_spec and override_spec["itemId"] != eid:
            errors.append(f"{label}: parent reuse itemId must equal {eid!r}, got {override_spec['itemId']!r}")

        item.update(override_spec)

        if "aliases" in override_spec:
            errors.extend(_validate_aliases(override_spec["aliases"], label))
            if isinstance(override_spec["aliases"], list):
                item["aliases"] = list(override_spec["aliases"])
        else:
            item["aliases"] = list(base_aliases)

        if "code" in override_spec:
            errors.extend(_code_syntax_errors(override_spec["code"], label))
        for field in _OPTIONAL_CHILD_STR_FIELDS:
            if field in override_spec and not isinstance(override_spec[field], str):
                errors.append(f"{label}: '{field}' must be a str")
    else:
        item["aliases"] = list(base_aliases)

    display_name = item.get("displayName", entry.get("title", ""))
    if not isinstance(display_name, str) or not display_name.strip():
        errors.append(f"{label}: 'displayName' must be a non-empty string")
        display_name = str(entry.get("title", ""))

    type_id = item.get("typeId", base_type_id)
    kind = item.get("kind", base_kind)
    snippet_key = item.get("snippetKey", eid)
    if not isinstance(snippet_key, str) or not snippet_key.strip():
        errors.append(f"{label}: 'snippetKey' must be a non-empty string")
        snippet_key = eid

    item.update(
        {
            "id": eid,
            "entryId": eid,
            "itemId": eid,
            "origin": origin,
            "typeId": type_id,
            "displayName": display_name.strip(),
            "kind": kind,
            "targetKey": "",
            "snippetKey": snippet_key,
            "isComposite": kind == "composite" or bool(entry.get("isComposite", False)),
        }
    )
    return item, errors


def _build_child_item(
    entry: Mapping[str, Any],
    spec: Mapping[str, Any],
    base_type_id: str,
    index: int,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Build and strictly validate a split child item (non-empty targetKey)."""
    eid = str(entry["id"])
    origin = str(entry.get("origin", ""))
    errors: List[str] = []

    target_key = spec.get("targetKey")
    if not isinstance(target_key, str) or not _TARGET_KEY_RE.match(target_key):
        return None, [f"SPECS[{eid!r}][{index}]: invalid targetKey {target_key!r} (expected lowercase kebab-case)"]

    item_id = f"{eid}/{target_key}"
    label = f"item {item_id}"

    if "origin" in spec and spec["origin"] != origin:
        errors.append(f"{label}: cannot override parent origin {origin!r} with {spec['origin']!r}")
    if "entryId" in spec and spec["entryId"] != eid:
        errors.append(f"{label}: mismatched entryId {spec['entryId']!r}")
    if "id" in spec and spec["id"] != eid:
        errors.append(f"{label}: cannot override parent id {eid!r} with {spec['id']!r}")
    if "itemId" in spec and spec["itemId"] != item_id:
        errors.append(f"{label}: mismatched itemId {spec['itemId']!r} (expected {item_id!r})")

    for field in _REQUIRED_CHILD_NONEMPTY_STR_FIELDS:
        val = spec.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{label}: missing or empty required string field {field!r}")
    for field in _REQUIRED_CHILD_STR_FIELDS:
        val = spec.get(field)
        if not isinstance(val, str):
            errors.append(f"{label}: missing or non-string required field {field!r}")

    if "aliases" not in spec:
        errors.append(f"{label}: missing required field 'aliases'")
        aliases: List[str] = []
    else:
        errors.extend(_validate_aliases(spec["aliases"], label))
        aliases = list(spec["aliases"]) if isinstance(spec["aliases"], list) else []

    if "code" in spec and isinstance(spec["code"], str) and spec["code"].strip():
        errors.extend(_code_syntax_errors(spec["code"], label))

    for field in _OPTIONAL_CHILD_STR_FIELDS:
        if field in spec and not isinstance(spec[field], str):
            errors.append(f"{label}: optional field {field!r} must be a str")

    if eid == _SUPPLEMENT_ENTRY_ID and "typeId" not in spec:
        errors.append(f"{label}: split items under {_SUPPLEMENT_ENTRY_ID!r} must explicitly specify 'typeId'")

    type_id = spec.get("typeId", base_type_id)
    kind = spec.get("kind", "control")
    snippet_key = spec.get("snippetKey") or target_key

    item: Dict[str, Any] = dict(entry)
    item.update(spec)
    # Split children must not inherit the parent page's aggregate keywords;
    # otherwise searching for one control matches sibling controls on the same page.
    if "keywords" not in spec:
        item["keywords"] = ""

    item.update(
        {
            "id": eid,
            "entryId": eid,
            "itemId": item_id,
            "origin": origin,
            "typeId": type_id,
            "displayName": spec.get("displayName", "").strip() if isinstance(spec.get("displayName"), str) else "",
            "kind": kind,
            "aliases": aliases,
            "targetKey": target_key,
            "snippetKey": snippet_key,
            "isComposite": kind == "composite",
        }
    )
    return item, errors


def build_navigation(
    entries: Optional[Sequence[Mapping[str, Any]]] = None,
    official_specs: Optional[Mapping[str, Any]] = None,
    custom_specs: Optional[Mapping[str, Any]] = None,
    *,
    assignments: Optional[Mapping[str, Tuple[str, str, str, Tuple[str, ...]]]] = None,
    strict: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Build ordered navigation ``(ITEMS, BY_ID)`` and optionally validate strictly."""
    src_entries = list(entries) if entries is not None else list(ALL_ENTRIES)
    src_assignments = assignments if assignments is not None else dev_metadata._ENTRY_TYPE_ASSIGNMENTS

    errors: List[str] = []
    entries_by_id: Dict[str, Mapping[str, Any]] = {}
    for entry in src_entries:
        eid = str(entry.get("id", ""))
        if not eid or not _ENTRY_ID_RE.match(eid):
            errors.append(f"invalid entry id in catalog: {eid!r}")
            continue
        if eid in entries_by_id:
            errors.append(f"duplicate entry id in catalog: {eid!r}")
            continue
        entries_by_id[eid] = entry

    combined_specs, spec_errors = _merge_specs(entries_by_id, official_specs, custom_specs)
    errors.extend(spec_errors)

    items: List[Dict[str, Any]] = []
    by_id: Dict[str, Dict[str, Any]] = {}

    for entry in src_entries:
        eid = str(entry.get("id", ""))
        if eid not in entries_by_id:
            continue
        origin = str(entry.get("origin", ""))
        if origin not in VALID_ORIGINS:
            errors.append(f"entry {eid}: invalid origin {origin!r}")

        assigned = src_assignments.get(eid)
        if assigned is None:
            errors.append(f"entry {eid}: missing mapping in dev_metadata._ENTRY_TYPE_ASSIGNMENTS")
            base_type_id, base_kind, base_aliases = "", "control", ()
        else:
            base_type_id, base_kind, _doc_page_id, base_aliases = assigned

        spec_list = combined_specs.get(eid)
        if spec_list is None:
            item, item_errors = _build_single_item(entry, base_type_id, base_kind, base_aliases)
            errors.extend(item_errors)
            items.append(item)
            if item["itemId"] in by_id:
                errors.append(f"duplicate itemId: {item['itemId']!r}")
            else:
                by_id[item["itemId"]] = item
        else:
            for idx, spec in enumerate(spec_list):
                if not isinstance(spec, Mapping):
                    errors.append(f"SPECS[{eid!r}][{idx}]: spec must be a dict")
                    continue
                target_key = spec.get("targetKey")
                if target_key == "":
                    item, item_errors = _build_single_item(
                        entry, base_type_id, base_kind, base_aliases, override_spec=spec
                    )
                    errors.extend(item_errors)
                else:
                    item, item_errors = _build_child_item(entry, spec, base_type_id, idx)
                    errors.extend(item_errors)
                    if item is None:
                        continue

                if item["itemId"] in by_id:
                    errors.append(f"duplicate itemId: {item['itemId']!r}")
                else:
                    by_id[item["itemId"]] = item
                items.append(item)

    errors.extend(validate_navigation(items=items, entries=src_entries))

    if strict and errors:
        raise ValueError("Gallery navigation validation failed:\n- " + "\n- ".join(errors))
    return items, by_id


def validate_navigation(
    items: Optional[Sequence[Mapping[str, Any]]] = None,
    entries: Optional[Sequence[Mapping[str, Any]]] = None,
) -> List[str]:
    """Validate an already-built navigation item list and return error messages."""
    src_items = ITEMS if items is None else items
    src_entries = ALL_ENTRIES if entries is None else entries

    errors: List[str] = []
    entries_by_id = {str(e["id"]): e for e in src_entries}
    seen_ids = set()
    covered_entries = set()

    for idx, item in enumerate(src_items):
        iid = item.get("itemId")
        eid = item.get("entryId")
        label = f"items[{idx}] ({iid!r})"

        if not isinstance(iid, str) or not iid:
            errors.append(f"{label}: invalid itemId")
            continue
        if iid in seen_ids:
            errors.append(f"duplicate itemId: {iid!r}")
        seen_ids.add(iid)

        if not isinstance(eid, str) or eid not in entries_by_id:
            errors.append(f"{label}: orphan entryId {eid!r}")
            continue
        covered_entries.add(eid)

        target_key = item.get("targetKey")
        if target_key == "":
            if iid != eid:
                errors.append(f"{label}: itemId must equal entryId {eid!r} when targetKey is empty")
        elif isinstance(target_key, str) and _TARGET_KEY_RE.match(target_key):
            expected_id = f"{eid}/{target_key}"
            if iid != expected_id:
                errors.append(f"{label}: expected itemId {expected_id!r}, got {iid!r}")
        else:
            errors.append(f"{label}: invalid targetKey {target_key!r}")

        parent = entries_by_id[eid]
        origin = item.get("origin")
        if origin not in VALID_ORIGINS or origin != parent.get("origin"):
            errors.append(f"{label}: origin mismatch {origin!r} != parent {parent.get('origin')!r}")

        type_id = item.get("typeId")
        if type_id not in VALID_TYPE_IDS:
            errors.append(f"{label}: invalid typeId {type_id!r}")

        kind = item.get("kind")
        if kind not in VALID_KINDS:
            errors.append(f"{label}: invalid kind {kind!r}")

        display_name = item.get("displayName")
        if not isinstance(display_name, str) or not display_name.strip():
            errors.append(f"{label}: displayName must be a non-empty string")

        errors.extend(_validate_aliases(item.get("aliases"), label))

        snippet_key = item.get("snippetKey")
        if not isinstance(snippet_key, str) or not snippet_key.strip():
            errors.append(f"{label}: snippetKey must be a non-empty string")

        errors.extend(_code_syntax_errors(item.get("code", ""), label))

        for field in ("summary", "module", "importPath", "signature"):
            val = item.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{label}: '{field}' must be a non-empty string")
        for field in ("methods", "signals"):
            val = item.get(field)
            if not isinstance(val, str):
                errors.append(f"{label}: '{field}' must be a str")

    missing = [eid for eid in entries_by_id if eid not in covered_entries]
    if missing:
        errors.append(f"uncovered catalog entries: {missing}")

    # Deduplicate while preserving order
    return list(dict.fromkeys(errors))


def _group_by_entry(items: Sequence[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for item in items:
        grouped.setdefault(item["entryId"], []).append(item)
    return grouped


OFFICIAL_SPECS: Dict[str, List[Dict[str, Any]]] = _load_optional_specs(_OFFICIAL_SPECS_MODULE)
CUSTOM_SPECS: Dict[str, List[Dict[str, Any]]] = _load_optional_specs(_CUSTOM_SPECS_MODULE)

ITEMS, BY_ID = build_navigation(
    ALL_ENTRIES,
    official_specs=OFFICIAL_SPECS,
    custom_specs=CUSTOM_SPECS,
    strict=True,
)
ITEMS_BY_ENTRY: Dict[str, List[Dict[str, Any]]] = _group_by_entry(ITEMS)
DEFAULT_ITEM_BY_ENTRY: Dict[str, str] = {
    eid: group[0]["itemId"] for eid, group in ITEMS_BY_ENTRY.items()
}
ENTRY_IDS: Tuple[str, ...] = tuple(ITEMS_BY_ENTRY.keys())


def get_item(item_id: str) -> Optional[Dict[str, Any]]:
    """Return the navigation item dict for ``item_id``, or None."""
    return BY_ID.get(item_id)


def get_entry_items(entry_id: str) -> List[Dict[str, Any]]:
    """Return all ordered navigation items belonging to ``entry_id``."""
    return list(ITEMS_BY_ENTRY.get(entry_id, ()))


def get_default_item_id(entry_id: str) -> Optional[str]:
    """Return the default itemId for a parent ``entry_id``, or None."""
    return DEFAULT_ITEM_BY_ENTRY.get(entry_id)


def resolve_entry_id(item_or_entry_id: str) -> Optional[str]:
    """Return parent entryId for an itemId or entryId, or None if unknown."""
    item = BY_ID.get(item_or_entry_id)
    if item is not None:
        return item["entryId"]
    if item_or_entry_id in ITEMS_BY_ENTRY:
        return item_or_entry_id
    return None


def type_label(type_id: str) -> str:
    """Return human-readable label for a functional ``type_id``."""
    if type_id == "ALL":
        return "全部类别"
    info = TYPE_MAP.get(type_id)
    return info["label"] if info else type_id


def origin_label(origin: str) -> str:
    """Return human-readable label for an ``origin`` value."""
    return ORIGIN_LABELS.get(origin, origin)
