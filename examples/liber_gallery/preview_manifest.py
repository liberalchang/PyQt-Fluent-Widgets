# coding:utf-8
"""Per-control preview factory manifest for Gallery screenshots and docs tooling.

Pure Python (no Qt/NumPy/Vispy imports at module level). Every Liber Gallery
navigation control is listed with the preview key that renders it on its own,
plus the legacy/overview preview factory it belongs to. Downstream screenshot
workers can iterate :data:`MANIFEST` or resolve a key through
``widget_previews.create_widget_preview``.
"""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, List, Tuple

from .catalog import ALL_ENTRIES, CATEGORY_MAP
from . import gallery_navigation as _navigation

# Split controls that also expose dedicated per-control preview factories
# (beyond their split target builder) so they can be rendered without the
# legacy slash-merged overview page.
PER_CONTROL_PREVIEW_FACTORY_KEYS: Dict[str, str] = {
    "enhanced-inputs/label-line-edit": "label_line_edit",
    "enhanced-inputs/clickable-slider": "clickable_slider",
    "enhanced-inputs/tool-tip-slider": "tool_tip_slider",
}

# Catalog entries whose slash-merged title names multiple controls that are not
# split into separate navigation items (manager/support classes tracked here).
_MERGED_COMPONENT_DEFS: Tuple[Tuple[str, str, str, str], ...] = (
    ("command-palette", "command-manager", "CommandManager", "command_manager"),
    ("command-palette", "command-palette", "CommandPalette", "command_palette"),
    ("scene-property-panel", "scene-property-panel", "ScenePropertyPanel", "scene_property_panel"),
    ("scene-property-panel", "scene-property-binder", "ScenePropertyBinder", "scene_property_binder"),
    ("echarts-chart", "echarts-widget", "EChartsWidget", "echarts_chart"),
    ("echarts-chart", "chart-manager", "ChartManager", "chart_manager"),
    ("menu-bar", "menu-bar", "MenuBar", "menu_bar"),
    ("menu-bar", "menu-bar-item", "MenuBarItem", "menu_bar_item"),
    ("hybrid-window", "fluent-hybrid-window", "FluentHybridWindow", "hybrid_window"),
    ("hybrid-window", "hybrid-splash-screen", "HybridSplashScreen", "hybrid_splash_screen"),
)

# Preview factories intentionally kept as grouped/overview pages. They render a
# whole combination/workbench page and do not replace per-control screenshots.
OVERVIEW_PREVIEW_FACTORY_KEYS: FrozenSet[str] = frozenset(
    {
        "enhanced_inputs",
        "color_pickers",
        "command_bar_variants",
        "tool_panel",
        "state_feedback",
        "status_indicators",
        "scene_overlays_measure",
        "ai_cards_diff",
        "fluent_splitter",
        "extra_icons",
        "vispy_2d_3d_drawing",
        "chat_native",
        "drawer_window",
        "official_media",
        "official_supplement",
        "official_icons",
        "official_material",
        "official_basic_input",
        "official_date_time",
        "official_dialogs",
        "official_layout",
        "official_menus",
        "official_navigation",
        "official_scroll",
        "official_status_info",
        "official_text",
        "official_view",
        "official_windows",
        "official_settings",
        "official_labels_avatars",
    }
)

_ENTRY_BY_ID: Dict[str, Dict[str, Any]] = {str(e["id"]): dict(e) for e in ALL_ENTRIES}


def _category_label(category_id: str) -> str:
    return str(CATEGORY_MAP.get(category_id, {}).get("label", ""))


def _build_rows() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in _navigation.ITEMS:
        item_id = str(item.get("itemId") or "")
        entry_id = str(item.get("entryId") or "")
        target_key = str(item.get("targetKey") or "")
        factory_key = str(item.get("previewFactory") or "")
        override = PER_CONTROL_PREVIEW_FACTORY_KEYS.get(item_id)
        if override:
            preview_key = override
        elif target_key:
            preview_key = item_id
        else:
            preview_key = factory_key
        category_id = str(item.get("categoryId") or "")
        kind = str(item.get("kind") or "control")
        rows.append(
            {
                "itemId": item_id,
                "entryId": entry_id,
                "targetKey": target_key,
                "componentId": "",
                "name": str(item.get("displayName") or item.get("title") or ""),
                "previewKey": preview_key,
                "previewFactory": factory_key,
                "origin": str(item.get("origin") or ""),
                "typeId": str(item.get("typeId") or ""),
                "categoryId": category_id,
                "categoryLabel": _category_label(category_id),
                "kind": kind,
                "combinedPage": kind == "composite",
                "isNavigationItem": True,
                "aliases": list(item.get("aliases") or []),
            }
        )
    return rows


def _build_merged_component_rows() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for entry_id, slug, name, preview_key in _MERGED_COMPONENT_DEFS:
        entry = _ENTRY_BY_ID.get(entry_id, {})
        category_id = str(entry.get("categoryId") or "")
        component_id = f"{entry_id}/{slug}"
        rows.append(
            {
                "itemId": component_id,
                "entryId": entry_id,
                "targetKey": "",
                "componentId": component_id,
                "name": name,
                "previewKey": preview_key,
                "previewFactory": str(entry.get("previewFactory") or ""),
                "origin": str(entry.get("origin") or ""),
                "typeId": "",
                "categoryId": category_id,
                "categoryLabel": _category_label(category_id),
                "kind": "control",
                "combinedPage": False,
                "isNavigationItem": False,
                "aliases": [name],
            }
        )
    return rows


MANIFEST: List[Dict[str, Any]] = _build_rows() + _build_merged_component_rows()
MANIFEST_BY_ID: Dict[str, Dict[str, Any]] = {str(row["itemId"]): row for row in MANIFEST}


def _build_factory_map() -> Dict[str, Dict[str, Any]]:
    factory_map: Dict[str, Dict[str, Any]] = {}

    def _add(factory_key: str, row: Dict[str, Any], *, is_overview: bool) -> None:
        entry = factory_map.setdefault(
            factory_key,
            {"previewFactory": factory_key, "isOverview": is_overview, "widgets": []},
        )
        if not is_overview:
            entry["isOverview"] = False
        if all(w["itemId"] != row["itemId"] for w in entry["widgets"]):
            entry["widgets"].append(
                {
                    "itemId": row["itemId"],
                    "componentId": row.get("componentId", ""),
                    "entryId": row["entryId"],
                    "name": row["name"],
                    "origin": row["origin"],
                    "typeId": row["typeId"],
                    "kind": row["kind"],
                }
            )

    for row in MANIFEST:
        if row.get("combinedPage"):
            _add(row["previewKey"], row, is_overview=True)
        else:
            _add(row["previewKey"], row, is_overview=False)
        # Legacy/overview catalog preview factory -> all controls under the entry.
        if row.get("isNavigationItem"):
            factory_key = row["previewFactory"]
            if factory_key:
                _add(factory_key, row, is_overview=factory_key in OVERVIEW_PREVIEW_FACTORY_KEYS)
    return factory_map


# preview factory key (or per-control previewKey) -> controls it renders.
PREVIEW_FACTORY_MAP: Dict[str, Dict[str, Any]] = _build_factory_map()


def preview_key_for(widget_id: str) -> str:
    """Return the canonical preview key for a navigation item or component id."""
    row = MANIFEST_BY_ID.get(widget_id)
    if row is not None:
        return str(row["previewKey"])
    return widget_id


def widget_ids_for_factory(factory_key: str) -> List[str]:
    """Return widget/item ids rendered by ``factory_key``."""
    entry = PREVIEW_FACTORY_MAP.get(factory_key)
    if not entry:
        return []
    return [str(w["itemId"]) for w in entry["widgets"]]


def per_control_rows() -> List[Dict[str, Any]]:
    """Return rows for controls that should each produce their own screenshot."""
    return [row for row in MANIFEST if not row.get("combinedPage")]


__all__ = [
    "MANIFEST",
    "MANIFEST_BY_ID",
    "OVERVIEW_PREVIEW_FACTORY_KEYS",
    "PER_CONTROL_PREVIEW_FACTORY_KEYS",
    "PREVIEW_FACTORY_MAP",
    "per_control_rows",
    "preview_key_for",
    "widget_ids_for_factory",
]
