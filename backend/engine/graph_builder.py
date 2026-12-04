"""Dataset loading, NetworkX MultiDiGraph construction, and indicator lookup."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Iterable

import networkx as nx
from pydantic import ValidationError

from backend.engine.confidence_engine import resolve_confidence
from backend.models.schemas import IndicatorRecord, RelationshipRecord

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_WORLD_PATH = BASE_DIR / "data" / "world.json"
DEFAULT_RELATIONSHIPS_PATH = BASE_DIR / "data" / "relationships.json"


@dataclass(frozen=True)
class MatchedIndicator:
    """Public representation of a graph node matched by indicator lookup."""

    id: str
    type: str
    value: str
    first_seen: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable node summary."""
        return {
            "id": self.id,
            "type": self.type,
            "value": self.value,
            "first_seen": self.first_seen,
            "metadata": dict(self.metadata),
        }


@dataclass
class InvestigationGraph:
    """Container holding the NetworkX MultiDiGraph and deterministic lookup indexes."""

    graph: nx.MultiDiGraph
    by_normalized_value: dict[str, list[str]]
    by_type_and_value: dict[tuple[str, str], list[str]]
    warnings: list[str] = field(default_factory=list)

    @property
    def node_count(self) -> int:
        return self.graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        return self.graph.number_of_edges()


def normalize_indicator_value(value: str | None) -> str:
    """Normalize an indicator value for consistent lookup matching."""
    if value is None:
        return ""
    return value.strip().lower()


def _coerce_raw_dict(item: Any) -> dict[str, Any] | None:
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "model_dump"):
        return item.model_dump(mode="json")
    return None


def _read_json_list(path: Path, root_key: str, warnings: list[str]) -> list[Any]:
    if not path.exists():
        warnings.append(f"Dataset file not found: {path}")
        return []
    try:
        raw_text = path.read_text(encoding="utf-8")
        if not raw_text.strip():
            warnings.append(f"Dataset file is empty: {path}")
            return []
        payload = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        warnings.append(f"Malformed JSON in {path}: {exc}")
        return []

    if not isinstance(payload, dict) or not isinstance(payload.get(root_key), list):
        warnings.append(f"Dataset {path} missing list field '{root_key}'")
        return []
    return payload[root_key]


def load_dataset(
    world_path: Path | str | None = None,
    relationships_path: Path | str | None = None,
    *,
    strict_schema: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Load and validate indicators and relationships from disk.

    Reuses backend.models.schemas (IndicatorRecord, RelationshipRecord) for
    schema validation while gracefully skipping and reporting malformed records.
    """
    w_path = Path(world_path) if world_path is not None else DEFAULT_WORLD_PATH
    r_path = Path(relationships_path) if relationships_path is not None else DEFAULT_RELATIONSHIPS_PATH
    warnings: list[str] = []

    raw_indicators = _read_json_list(w_path, "indicators", warnings)
    raw_relationships = _read_json_list(r_path, "relationships", warnings)

    indicators: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_indicators):
        raw = _coerce_raw_dict(item)
        if raw is None:
            warnings.append(f"Skipping non-object indicator at index {idx}")
            continue
        if strict_schema:
            try:
                validated = IndicatorRecord.model_validate(raw)
                indicators.append(validated.model_dump(mode="json"))
            except ValidationError as exc:
                warnings.append(f"Skipping malformed indicator at index {idx}: {exc.errors()[0]['msg']}")
        else:
            if not raw.get("id") or not raw.get("type") or not raw.get("value"):
                warnings.append(f"Skipping indicator missing required fields at index {idx}")
                continue
            indicators.append(raw)

    relationships: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_relationships):
        raw = _coerce_raw_dict(item)
        if raw is None:
            warnings.append(f"Skipping non-object relationship at index {idx}")
            continue
        if strict_schema:
            try:
                validated = RelationshipRecord.model_validate(raw)
                relationships.append(validated.model_dump(mode="json"))
            except ValidationError as exc:
                warnings.append(
                    f"Skipping malformed relationship at index {idx}: {exc.errors()[0]['msg']}"
                )
        else:
            if not raw.get("id") or not raw.get("source") or not raw.get("target") or not raw.get("type"):
                warnings.append(f"Skipping relationship missing required fields at index {idx}")
                continue
            relationships.append(raw)

    return indicators, relationships, warnings


def build_graph(
    indicators: Iterable[Any],
    relationships: Iterable[Any],
    *,
    initial_warnings: list[str] | None = None,
) -> InvestigationGraph:
    """Construct a NetworkX MultiDiGraph and indicator lookup indexes."""
    graph = nx.MultiDiGraph()
    by_normalized_value: dict[str, list[str]] = defaultdict(list)
    by_type_and_value: dict[tuple[str, str], list[str]] = defaultdict(list)
    warnings: list[str] = list(initial_warnings or [])

    for idx, item in enumerate(indicators):
        raw = _coerce_raw_dict(item)
        if raw is None:
            warnings.append(f"Ignored non-dict indicator record at index {idx}")
            continue

        node_id = str(raw.get("id") or "").strip()
        ind_type = str(raw.get("type") or "").strip().lower()
        ind_value = str(raw.get("value") or "").strip()
        if not node_id or not ind_type or not ind_value:
            warnings.append(f"Ignored indicator missing id/type/value at index {idx}")
            continue

        if graph.has_node(node_id):
            warnings.append(f"Duplicate indicator node ID '{node_id}' ignored")
            continue

        norm_val = normalize_indicator_value(ind_value)
        first_seen = raw.get("first_seen")
        if first_seen is not None and not isinstance(first_seen, str):
            first_seen = str(first_seen)
        metadata = raw.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}

        graph.add_node(
            node_id,
            id=node_id,
            type=ind_type,
            value=ind_value,
            normalized_value=norm_val,
            first_seen=first_seen,
            metadata=dict(metadata),
        )
        by_normalized_value[norm_val].append(node_id)
        by_type_and_value[(ind_type, norm_val)].append(node_id)

    for key in by_normalized_value:
        by_normalized_value[key].sort()
    for key in by_type_and_value:
        by_type_and_value[key].sort()

    seen_rel_ids: set[str] = set()
    for idx, item in enumerate(relationships):
        raw = _coerce_raw_dict(item)
        if raw is None:
            warnings.append(f"Ignored non-dict relationship record at index {idx}")
            continue

        rel_id = str(raw.get("id") or f"REL-AUTO-{idx + 1}").strip()
        source_id = str(raw.get("source") or "").strip()
        target_id = str(raw.get("target") or "").strip()
        rel_type = str(raw.get("type") or "").strip()

        if not source_id or not target_id or not rel_type:
            warnings.append(f"Ignored relationship '{rel_id}' missing source/target/type")
            continue
        if rel_id in seen_rel_ids:
            warnings.append(f"Duplicate relationship ID '{rel_id}' ignored")
            continue
        if not graph.has_node(source_id) or not graph.has_node(target_id):
            warnings.append(
                f"Ignored relationship '{rel_id}' with missing endpoint(s): "
                f"{source_id} -> {target_id}"
            )
            continue

        seen_rel_ids.add(rel_id)
        raw_confidence = raw.get("confidence")
        score, resolved_level, conf_valid = resolve_confidence(
            raw_confidence, relationship_type=rel_type
        )
        if not conf_valid:
            warnings.append(
                f"Relationship '{rel_id}' ({source_id} -> {target_id}, {rel_type}) "
                f"has missing or invalid confidence ({raw_confidence!r})."
            )
        evidence = raw.get("evidence")
        observed_at = raw.get("observed_at")
        if observed_at is not None and not isinstance(observed_at, str):
            observed_at = str(observed_at)

        graph.add_edge(
            source_id,
            target_id,
            key=rel_id,
            id=rel_id,
            source=source_id,
            target=target_id,
            type=rel_type,
            confidence=raw_confidence,
            confidence_level=resolved_level,
            confidence_score=score,
            confidence_valid=conf_valid,
            evidence=evidence,
            observed_at=observed_at,
        )

    return InvestigationGraph(
        graph=graph,
        by_normalized_value=dict(by_normalized_value),
        by_type_and_value=dict(by_type_and_value),
        warnings=warnings,
    )


def build_graph_from_files(
    world_path: Path | str | None = None,
    relationships_path: Path | str | None = None,
    *,
    strict_schema: bool = True,
) -> InvestigationGraph:
    """Convenience loader that reads dataset files and builds an InvestigationGraph."""
    indicators, relationships, warnings = load_dataset(
        world_path=world_path,
        relationships_path=relationships_path,
        strict_schema=strict_schema,
    )
    return build_graph(indicators, relationships, initial_warnings=warnings)


def lookup_indicator(
    inv_graph: InvestigationGraph,
    indicator_value: str | None,
    indicator_type: str | None = None,
) -> list[MatchedIndicator]:
    """Identify matching graph node(s) for an indicator value (and optional type)."""
    norm_val = normalize_indicator_value(indicator_value)
    if not norm_val:
        return []

    if indicator_type is not None:
        norm_type = indicator_type.strip().lower()
        node_ids = inv_graph.by_type_and_value.get((norm_type, norm_val), [])
    else:
        node_ids = inv_graph.by_normalized_value.get(norm_val, [])

    matches: list[MatchedIndicator] = []
    for node_id in node_ids:
        attrs = inv_graph.graph.nodes[node_id]
        matches.append(
            MatchedIndicator(
                id=attrs["id"],
                type=attrs["type"],
                value=attrs["value"],
                first_seen=attrs.get("first_seen"),
                metadata=dict(attrs.get("metadata") or {}),
            )
        )
    return matches
