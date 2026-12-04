"""Graph-based BFS/DFS investigation engine with confidence-gated expansion."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Literal

from backend.engine.confidence_engine import ConfidencePolicy, EdgeConfidenceDecision
from backend.engine.graph_builder import (
    InvestigationGraph,
    MatchedIndicator,
    build_graph_from_files,
    lookup_indicator,
)

TraversalAlgorithm = Literal["bfs", "dfs"]


@dataclass(frozen=True)
class PathStep:
    """Single hop in an investigation path from a matched seed node."""

    relationship_id: str
    relationship_type: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    confidence_score: float
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "relationship_id": self.relationship_id,
            "relationship_type": self.relationship_type,
            "source_id": self.source_id,
            "target_id": self.target_id,
            "source_value": self.source_value,
            "target_value": self.target_value,
            "confidence_score": self.confidence_score,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class DiscoveredEntity:
    """Entity reached through qualifying relationship traversal."""

    id: str
    type: str
    value: str
    first_seen: str | None
    metadata: dict[str, Any]
    traversal_depth: int
    investigation_path: list[PathStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "value": self.value,
            "first_seen": self.first_seen,
            "metadata": dict(self.metadata),
            "traversal_depth": self.traversal_depth,
            "investigation_path": [step.to_dict() for step in self.investigation_path],
        }


@dataclass(frozen=True)
class QualifyingRelationship:
    """Relationship that met its type-specific threshold and was preserved as evidence."""

    id: str
    type: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    confidence: Any
    confidence_score: float
    evidence: str
    observed_at: str | None
    traversal_depth: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "source": self.source_id,
            "target": self.target_id,
            "source_value": self.source_value,
            "target_value": self.target_value,
            "confidence": self.confidence,
            "confidence_score": self.confidence_score,
            "evidence": self.evidence,
            "observed_at": self.observed_at,
            "traversal_depth": self.traversal_depth,
        }


@dataclass(frozen=True)
class RejectedRelationship:
    """Relationship excluded from expansion because it failed its confidence threshold."""

    id: str
    type: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    confidence: Any
    confidence_score: float
    threshold_required: float
    evidence: str
    rejection_reason: str
    traversal_depth: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "source": self.source_id,
            "target": self.target_id,
            "source_value": self.source_value,
            "target_value": self.target_value,
            "confidence": self.confidence,
            "confidence_score": self.confidence_score,
            "threshold_required": self.threshold_required,
            "evidence": self.evidence,
            "rejection_reason": self.rejection_reason,
            "traversal_depth": self.traversal_depth,
        }


@dataclass(frozen=True)
class InvestigationResult:
    """Structured investigation output containing zero internal NetworkX objects."""

    starting_indicator: str
    algorithm: TraversalAlgorithm
    max_depth: int
    status: Literal["ok", "not_found", "empty_dataset"]
    matched_nodes: list[MatchedIndicator]
    discovered_entities: list[DiscoveredEntity]
    discovered_relationships: list[QualifyingRelationship]
    rejected_relationships: list[RejectedRelationship]
    warnings: list[str] = field(default_factory=list)

    @property
    def summary(self) -> dict[str, Any]:
        max_reached = max(
            (entity.traversal_depth for entity in self.discovered_entities),
            default=0,
        )
        return {
            "matched_count": len(self.matched_nodes),
            "discovered_entities_count": len(self.discovered_entities),
            "discovered_relationships_count": len(self.discovered_relationships),
            "rejected_relationships_count": len(self.rejected_relationships),
            "max_depth_reached": max_reached,
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize investigation output into plain JSON-safe primitives."""
        return {
            "starting_indicator": self.starting_indicator,
            "algorithm": self.algorithm,
            "max_depth": self.max_depth,
            "status": self.status,
            "summary": self.summary,
            "matched_nodes": [node.to_dict() for node in self.matched_nodes],
            "discovered_entities": [entity.to_dict() for entity in self.discovered_entities],
            "discovered_relationships": [rel.to_dict() for rel in self.discovered_relationships],
            "rejected_relationships": [rel.to_dict() for rel in self.rejected_relationships],
            "investigation_paths": {
                entity.id: [step.to_dict() for step in entity.investigation_path]
                for entity in self.discovered_entities
            },
            "warnings": list(self.warnings),
        }


def _iter_incident_edges(
    inv_graph: InvestigationGraph,
    node_id: str,
) -> list[tuple[str, str, dict[str, Any]]]:
    """Return deterministic sorted list of (neighbor_id, edge_id, edge_attrs)."""
    graph = inv_graph.graph
    edges: list[tuple[str, str, dict[str, Any]]] = []

    for _, target_id, _key, attrs in graph.out_edges(node_id, keys=True, data=True):
        edges.append((target_id, str(attrs.get("id", "")), attrs))

    for source_id, _, _key, attrs in graph.in_edges(node_id, keys=True, data=True):
        # Avoid duplicating self-loops already collected from out_edges
        if source_id != node_id:
            edges.append((source_id, str(attrs.get("id", "")), attrs))

    edges.sort(key=lambda item: (item[1], item[0]))
    return edges


def _make_qualifying_rel(
    inv_graph: InvestigationGraph,
    attrs: dict[str, Any],
    decision: EdgeConfidenceDecision,
    depth: int,
) -> QualifyingRelationship:
    src_id = attrs["source"]
    tgt_id = attrs["target"]
    return QualifyingRelationship(
        id=attrs["id"],
        type=attrs["type"],
        source_id=src_id,
        target_id=tgt_id,
        source_value=inv_graph.graph.nodes[src_id]["value"],
        target_value=inv_graph.graph.nodes[tgt_id]["value"],
        confidence=attrs.get("confidence"),
        confidence_score=decision.confidence_score,
        evidence=attrs.get("evidence", ""),
        observed_at=attrs.get("observed_at"),
        traversal_depth=depth,
    )


def _make_rejected_rel(
    inv_graph: InvestigationGraph,
    attrs: dict[str, Any],
    decision: EdgeConfidenceDecision,
    depth: int,
) -> RejectedRelationship:
    src_id = attrs["source"]
    tgt_id = attrs["target"]
    return RejectedRelationship(
        id=attrs["id"],
        type=attrs["type"],
        source_id=src_id,
        target_id=tgt_id,
        source_value=inv_graph.graph.nodes[src_id]["value"],
        target_value=inv_graph.graph.nodes[tgt_id]["value"],
        confidence=attrs.get("confidence"),
        confidence_score=decision.confidence_score,
        threshold_required=decision.threshold_required,
        evidence=attrs.get("evidence", ""),
        rejection_reason=decision.reason,
        traversal_depth=depth,
    )


def _build_path_step(
    inv_graph: InvestigationGraph,
    attrs: dict[str, Any],
    decision: EdgeConfidenceDecision,
) -> PathStep:
    src_id = attrs["source"]
    tgt_id = attrs["target"]
    return PathStep(
        relationship_id=attrs["id"],
        relationship_type=attrs["type"],
        source_id=src_id,
        target_id=tgt_id,
        source_value=inv_graph.graph.nodes[src_id]["value"],
        target_value=inv_graph.graph.nodes[tgt_id]["value"],
        confidence_score=decision.confidence_score,
        evidence=attrs.get("evidence", ""),
    )


def investigate(
    inv_graph: InvestigationGraph,
    indicator_value: str,
    *,
    algorithm: TraversalAlgorithm = "bfs",
    max_depth: int = 4,
    indicator_type: str | None = None,
    confidence_policy: ConfidencePolicy | None = None,
) -> InvestigationResult:
    """Traverse the relationship graph from matched indicator node(s) using BFS or DFS."""
    if algorithm not in ("bfs", "dfs"):
        raise ValueError(f"Unsupported traversal algorithm '{algorithm}'; expected 'bfs' or 'dfs'")
    if max_depth < 0:
        raise ValueError(f"max_depth must be >= 0, got {max_depth}")

    policy = confidence_policy or ConfidencePolicy()

    if inv_graph.node_count == 0:
        return InvestigationResult(
            starting_indicator=indicator_value,
            algorithm=algorithm,
            max_depth=max_depth,
            status="empty_dataset",
            matched_nodes=[],
            discovered_entities=[],
            discovered_relationships=[],
            rejected_relationships=[],
            warnings=list(inv_graph.warnings),
        )

    matched_nodes = lookup_indicator(
        inv_graph,
        indicator_value,
        indicator_type=indicator_type,
    )
    if not matched_nodes:
        return InvestigationResult(
            starting_indicator=indicator_value,
            algorithm=algorithm,
            max_depth=max_depth,
            status="not_found",
            matched_nodes=[],
            discovered_entities=[],
            discovered_relationships=[],
            rejected_relationships=[],
            warnings=list(inv_graph.warnings),
        )

    visited: set[str] = {node.id for node in matched_nodes}
    seen_edge_ids: set[str] = set()
    discovered_entities: list[DiscoveredEntity] = []
    discovered_relationships: list[QualifyingRelationship] = []
    rejected_relationships: list[RejectedRelationship] = []

    frontier: deque[tuple[str, int, list[PathStep]]] | list[tuple[str, int, list[PathStep]]]
    if algorithm == "bfs":
        frontier = deque((node.id, 0, []) for node in matched_nodes)
    else:
        # Push in reverse order so popping yields matched nodes in sorted ID order.
        frontier = [(node.id, 0, []) for node in reversed(matched_nodes)]

    while frontier:
        if algorithm == "bfs":
            assert isinstance(frontier, deque)
            current_id, current_depth, current_path = frontier.popleft()
        else:
            assert isinstance(frontier, list)
            current_id, current_depth, current_path = frontier.pop()

        if current_depth >= max_depth:
            continue

        next_items: list[tuple[str, int, list[PathStep]]] = []
        for neighbor_id, edge_id, edge_attrs in _iter_incident_edges(inv_graph, current_id):
            if edge_id in seen_edge_ids:
                continue
            seen_edge_ids.add(edge_id)

            decision = policy.evaluate_edge(
                edge_attrs.get("type", ""),
                edge_attrs.get("confidence"),
            )
            next_depth = current_depth + 1

            if not decision.qualifies:
                rejected_relationships.append(
                    _make_rejected_rel(inv_graph, edge_attrs, decision, next_depth)
                )
                continue

            discovered_relationships.append(
                _make_qualifying_rel(inv_graph, edge_attrs, decision, next_depth)
            )

            # Confidence filtering happens strictly before adding neighbor to visited/frontier.
            if neighbor_id not in visited:
                visited.add(neighbor_id)
                new_path = current_path + [_build_path_step(inv_graph, edge_attrs, decision)]
                node_attrs = inv_graph.graph.nodes[neighbor_id]
                discovered_entities.append(
                    DiscoveredEntity(
                        id=node_attrs["id"],
                        type=node_attrs["type"],
                        value=node_attrs["value"],
                        first_seen=node_attrs.get("first_seen"),
                        metadata=dict(node_attrs.get("metadata") or {}),
                        traversal_depth=next_depth,
                        investigation_path=new_path,
                    )
                )
                next_items.append((neighbor_id, next_depth, new_path))

        if algorithm == "bfs":
            assert isinstance(frontier, deque)
            frontier.extend(next_items)
        else:
            assert isinstance(frontier, list)
            frontier.extend(reversed(next_items))

    return InvestigationResult(
        starting_indicator=indicator_value,
        algorithm=algorithm,
        max_depth=max_depth,
        status="ok",
        matched_nodes=matched_nodes,
        discovered_entities=discovered_entities,
        discovered_relationships=discovered_relationships,
        rejected_relationships=rejected_relationships,
        warnings=list(inv_graph.warnings),
    )


def investigate_bfs(
    inv_graph: InvestigationGraph,
    indicator_value: str,
    *,
    max_depth: int = 4,
    indicator_type: str | None = None,
    confidence_policy: ConfidencePolicy | None = None,
) -> InvestigationResult:
    """Run a Breadth-First Search (BFS) relationship investigation."""
    return investigate(
        inv_graph,
        indicator_value,
        algorithm="bfs",
        max_depth=max_depth,
        indicator_type=indicator_type,
        confidence_policy=confidence_policy,
    )


def investigate_dfs(
    inv_graph: InvestigationGraph,
    indicator_value: str,
    *,
    max_depth: int = 4,
    indicator_type: str | None = None,
    confidence_policy: ConfidencePolicy | None = None,
) -> InvestigationResult:
    """Run a Depth-First Search (DFS) relationship investigation."""
    return investigate(
        inv_graph,
        indicator_value,
        algorithm="dfs",
        max_depth=max_depth,
        indicator_type=indicator_type,
        confidence_policy=confidence_policy,
    )


class GraphInvestigationEngine:
    """Stateful wrapper managing dataset graph loading, lookup, and BFS/DFS queries."""

    def __init__(
        self,
        inv_graph: InvestigationGraph,
        confidence_policy: ConfidencePolicy | None = None,
    ) -> None:
        self.inv_graph = inv_graph
        self.confidence_policy = confidence_policy or ConfidencePolicy()

    @classmethod
    def from_files(
        cls,
        world_path: str | None = None,
        relationships_path: str | None = None,
        *,
        strict_schema: bool = True,
        confidence_policy: ConfidencePolicy | None = None,
    ) -> GraphInvestigationEngine:
        """Build an engine directly from JSON dataset paths."""
        inv_graph = build_graph_from_files(
            world_path=world_path,
            relationships_path=relationships_path,
            strict_schema=strict_schema,
        )
        return cls(inv_graph=inv_graph, confidence_policy=confidence_policy)

    def lookup(
        self,
        indicator_value: str,
        indicator_type: str | None = None,
    ) -> list[MatchedIndicator]:
        """Lookup graph node(s) matching the given indicator value."""
        return lookup_indicator(self.inv_graph, indicator_value, indicator_type=indicator_type)

    def investigate(
        self,
        indicator_value: str,
        *,
        algorithm: TraversalAlgorithm = "bfs",
        max_depth: int = 4,
        indicator_type: str | None = None,
    ) -> InvestigationResult:
        """Run a controlled BFS or DFS investigation from an indicator value."""
        return investigate(
            self.inv_graph,
            indicator_value,
            algorithm=algorithm,
            max_depth=max_depth,
            indicator_type=indicator_type,
            confidence_policy=self.confidence_policy,
        )
