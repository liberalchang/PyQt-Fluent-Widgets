# coding:utf-8
"""Composable extension protocols for DrawingView (§7.2).

Extensions may inspect the document and return snap candidates, constraint
evaluations, property descriptions, relation deltas, or adapter snapshots,
but MUST NEVER mutate the document directly.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

MIXED_VALUE = object()


@dataclass
class SnapCandidate:
    """One snap suggestion returned by a SnapProvider."""

    id: str
    world_pos: Tuple[float, float]
    screen_dist_px: float
    source: str
    priority: int = 10
    label: str = ""
    target_entity_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationIssue:
    """Validation or conflict finding returned by a provider."""

    severity: str  # "info" | "warning" | "error"
    code: str
    message: str
    entity_ids: Tuple[str, ...] = ()
    options: Tuple[str, ...] = ()
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConstraintResult:
    """Evaluation result from a ConstraintProvider."""

    ok: bool
    adjusted_point: Optional[Tuple[float, float]] = None
    issues: List[ValidationIssue] = field(default_factory=list)
    options: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class PropertyField:
    """Context property descriptor for single or multi-selection panels."""

    key: str
    label: str
    value: Any
    kind: str = "text"  # "text" | "number" | "color" | "bool" | "choice"
    readonly: bool = False
    readonly_reason: str = ""
    mixed: bool = False
    unit: str = ""
    options: Optional[List[Tuple[str, Any]]] = None


class ToolProvider:
    """Provides custom tool metadata and gesture specs."""

    provider_id: str = "tool"

    def list_tools(self) -> List[Dict[str, Any]]:
        return []


class SnapProvider:
    """Provides prioritized snap candidates within screen pixel tolerance."""

    provider_id: str = "snap"

    def find_candidates(
        self,
        document: Any,
        world_pos: Tuple[float, float],
        px_to_world: float,
        radius_px: float = 12.0,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SnapCandidate]:
        return []


class ConstraintProvider:
    """Evaluates candidate geometry/points and returns adjustments or conflicts."""

    provider_id: str = "constraint"

    def evaluate(
        self,
        document: Any,
        candidate: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> ConstraintResult:
        return ConstraintResult(ok=True)


class PropertyProvider:
    """Provides editable/read-only property descriptors for a selection."""

    provider_id: str = "property"

    def describe(self, document: Any, entity_ids: Sequence[str]) -> List[PropertyField]:
        return []


class RelationProvider:
    """Collects affected entities, validates references, and proposes linked updates."""

    provider_id: str = "relation"

    def validate_delete(self, document: Any, entity_ids: Sequence[str]) -> List[ValidationIssue]:
        return []

    def propose_move_updates(
        self,
        document: Any,
        moved_ids: Sequence[str],
        dx: float,
        dy: float,
    ) -> Dict[str, Any]:
        return {}


class DocumentAdapter:
    """Serializes/validates domain metadata or external formats around DrawingDocument."""

    adapter_id: str = "document"

    def export_payload(self, document: Any) -> Dict[str, Any]:
        return document.to_snapshot()

    def import_payload(self, payload: Dict[str, Any]) -> Any:
        from .document import DrawingDocument
        return DrawingDocument.from_snapshot(payload)


class ExtensionRegistry:
    """Central registry for optional engineering and map extension providers."""

    def __init__(self):
        self.tools: List[ToolProvider] = []
        self.snaps: List[SnapProvider] = []
        self.constraints: List[ConstraintProvider] = []
        self.properties: List[PropertyProvider] = []
        self.relations: List[RelationProvider] = []
        self.adapters: Dict[str, DocumentAdapter] = {}

    def register_tool(self, provider: ToolProvider) -> None:
        self.tools.append(provider)

    def register_snap(self, provider: SnapProvider) -> None:
        self.snaps.append(provider)

    def register_constraint(self, provider: ConstraintProvider) -> None:
        self.constraints.append(provider)

    def register_property(self, provider: PropertyProvider) -> None:
        self.properties.append(provider)

    def register_relation(self, provider: RelationProvider) -> None:
        self.relations.append(provider)

    def register_adapter(self, adapter: DocumentAdapter) -> None:
        self.adapters[adapter.adapter_id] = adapter

    def query_snaps(
        self,
        document: Any,
        world_pos: Tuple[float, float],
        px_to_world: float,
        radius_px: float = 12.0,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SnapCandidate]:
        """Collect candidates from all SnapProviders sorted by (priority DESC, screen_dist ASC, id)."""
        candidates: List[SnapCandidate] = []
        for provider in self.snaps:
            candidates.extend(
                provider.find_candidates(document, world_pos, px_to_world, radius_px, context)
            )
        candidates.sort(key=lambda c: (-c.priority, c.screen_dist_px, c.id))
        return candidates

    def validate_delete(self, document: Any, entity_ids: Sequence[str]) -> List[ValidationIssue]:
        issues: List[ValidationIssue] = []
        for provider in self.relations:
            issues.extend(provider.validate_delete(document, entity_ids))
        return issues


def summarize_selection_styles(primitives: Sequence[Any]) -> Dict[str, Any]:
    """Compute common editable style fields across a (possibly heterogeneous) selection.

    Differing values are reported as ``MIXED_VALUE`` so the UI displays 「多种值」
    and only commits fields explicitly edited by the user (§5.1).
    """
    if not primitives:
        return {}

    line_types = {"line", "bezier", "arc"}
    shape_types = {"rectangle", "circle", "polygon"}

    stroke_colors = []
    stroke_widths = []
    fill_colors = []
    fill_enabled = []

    for prim in primitives:
        data = prim.data if hasattr(prim, "data") else prim
        st = data.style
        t = data.type_name
        if t in line_types:
            stroke_colors.append(tuple(round(float(c), 6) for c in st.lineColor))
            stroke_widths.append(float(st.lineWidth))
        elif t in shape_types:
            stroke_colors.append(tuple(round(float(c), 6) for c in st.borderColor))
            stroke_widths.append(float(st.borderWidth))
            fill_colors.append(tuple(round(float(c), 6) for c in st.fillColor))
            fill_enabled.append(bool(st.filled))
        elif t in ("point", "markers"):
            stroke_colors.append(tuple(round(float(c), 6) for c in st.borderColor))
            stroke_widths.append(float(st.borderWidth))
            fill_colors.append(tuple(round(float(c), 6) for c in st.fillColor))

    def _collapse(values):
        if not values:
            return None
        first = values[0]
        return first if all(v == first for v in values[1:]) else MIXED_VALUE

    out: Dict[str, Any] = {}
    if stroke_colors:
        out["strokeColor"] = _collapse(stroke_colors)
    if stroke_widths:
        out["strokeWidth"] = _collapse(stroke_widths)
    if fill_colors and all((p.data if hasattr(p, "data") else p).type_name not in line_types for p in primitives):
        out["fillColor"] = _collapse(fill_colors)
    if fill_enabled and all((p.data if hasattr(p, "data") else p).type_name in shape_types for p in primitives):
        out["filled"] = _collapse(fill_enabled)
    return out
