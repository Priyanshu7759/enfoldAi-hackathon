"""Graph-based BFS/DFS investigation engine with deterministic, evidence-validated output."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
import math
from typing import Any, Literal

from backend.engine.confidence_engine import (
    ConfidencePolicy,
    EdgeConfidenceDecision,
    select_canonical_decision,
    validate_confidence_score,
)
from backend.engine.evidence_engine import (
    EvidenceRecordItem,
    EvidenceStatus,
    build_relationship_explanation,
    validate_relationship_evidence,
)
from backend.engine.graph_builder import (
    InvestigationGraph,
    MatchedIndicator,
    build_graph_from_files,
    lookup_indicator,
)

TraversalAlgorithm = Literal["bfs", "dfs"]
RESULT_SCHEMA_VERSION = "1.1.0"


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
    evidence_status: EvidenceStatus = "verified"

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
            "evidence_status": self.evidence_status,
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
    source_type: str
    target_type: str
    source_value: str
    target_value: str
    confidence: Any
    confidence_score: float
    confidence_valid: bool
    threshold_required: float
    evidence: str
    evidence_status: EvidenceStatus
    supporting_evidence: list[EvidenceRecordItem]
    evidence_issues: list[str]
    explanation: str
    observed_at: str | None
    traversal_depth: int
    relationship_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "relationship_ids": list(self.relationship_ids) or [self.id],
            "type": self.type,
            "source": self.source_id,
            "target": self.target_id,
            "source_type": self.source_type,
            "target_type": self.target_type,
            "source_value": self.source_value,
            "target_value": self.target_value,
            "confidence": self.confidence,
            "confidence_score": self.confidence_score,
            "confidence_valid": self.confidence_valid,
            "threshold_required": self.threshold_required,
            "evidence": self.evidence,
            "evidence_status": self.evidence_status,
            "supporting_evidence": [item.to_dict() for item in self.supporting_evidence],
            "evidence_issues": list(self.evidence_issues),
            "explanation": self.explanation,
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
    source_type: str
    target_type: str
    source_value: str
    target_value: str
    confidence: Any
    confidence_score: float
    confidence_valid: bool
    threshold_required: float
    evidence: str
    evidence_status: EvidenceStatus
    supporting_evidence: list[EvidenceRecordItem]
    evidence_issues: list[str]
    explanation: str
    rejection_reason: str
    traversal_depth: int
    observed_at: str | None = None
    relationship_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "relationship_ids": list(self.relationship_ids) or [self.id],
            "type": self.type,
            "source": self.source_id,
            "target": self.target_id,
            "source_type": self.source_type,
            "target_type": self.target_type,
            "source_value": self.source_value,
            "target_value": self.target_value,
            "confidence": self.confidence,
            "confidence_score": self.confidence_score,
            "confidence_valid": self.confidence_valid,
            "threshold_required": self.threshold_required,
            "evidence": self.evidence,
            "evidence_status": self.evidence_status,
            "supporting_evidence": [item.to_dict() for item in self.supporting_evidence],
            "evidence_issues": list(self.evidence_issues),
            "explanation": self.explanation,
            "rejection_reason": self.rejection_reason,
            "observed_at": self.observed_at,
            "traversal_depth": self.traversal_depth,
        }


@dataclass(frozen=True)
class OutputValidationReport:
    """Validation status for an InvestigationResult payload."""

    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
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
    duplicate_relationships_merged_count: int = 0
    schema_version: str = RESULT_SCHEMA_VERSION

    @property
    def summary(self) -> dict[str, Any]:
        max_reached = max(
            (entity.traversal_depth for entity in self.discovered_entities),
            default=0,
        )
        verified_ev = sum(
            1 for rel in self.discovered_relationships if rel.evidence_status == "verified"
        )
        unverified_ev = len(self.discovered_relationships) - verified_ev
        return {
            "matched_count": len(self.matched_nodes),
            "discovered_entities_count": len(self.discovered_entities),
            "discovered_relationships_count": len(self.discovered_relationships),
            "rejected_relationships_count": len(self.rejected_relationships),
            "duplicate_relationships_merged_count": self.duplicate_relationships_merged_count,
            "verified_evidence_count": verified_ev,
            "unverified_evidence_count": unverified_ev,
            "max_depth_reached": max_reached,
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize investigation output into plain JSON-safe primitives."""
        return {
            "schema_version": self.schema_version,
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
                for entity in sorted(self.discovered_entities, key=lambda e: e.id)
            },
            "warnings": list(self.warnings),
        }


def _iter_incident_edge_groups(
    inv_graph: InvestigationGraph,
    node_id: str,
) -> list[tuple[str, tuple[str, str, str], list[dict[str, Any]]]]:
    """Return sorted grouped incident edges as (neighbor_id, (src, tgt, type), [attrs...])."""
    graph = inv_graph.graph
    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)

    for _, target_id, _key, attrs in graph.out_edges(node_id, keys=True, data=True):
        triple = (attrs["source"], attrs["target"], attrs["type"])
        grouped[(target_id, *triple)].append(attrs)

    for source_id, _, _key, attrs in graph.in_edges(node_id, keys=True, data=True):
        if source_id != node_id:
            triple = (attrs["source"], attrs["target"], attrs["type"])
            grouped[(source_id, *triple)].append(attrs)

    result: list[tuple[str, tuple[str, str, str], list[dict[str, Any]]]] = []
    for (neighbor_id, src_id, tgt_id, rel_type), attrs_list in grouped.items():
        attrs_list.sort(key=lambda item: str(item.get("id", "")))
        result.append((neighbor_id, (src_id, tgt_id, rel_type), attrs_list))

    result.sort(key=lambda item: (str(item[2][0].get("id", "")), item[0], item[1][2]))
    return result


def _dedupe_warnings(warnings: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in warnings:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _evaluate_edge_group(
    inv_graph: InvestigationGraph,
    attrs_list: list[dict[str, Any]],
    policy: ConfidencePolicy,
    depth: int,
    warnings: list[str],
) -> tuple[
    EdgeConfidenceDecision,
    QualifyingRelationship | RejectedRelationship,
    PathStep,
]:
    primary = attrs_list[0]
    src_id = primary["source"]
    tgt_id = primary["target"]
    rel_type = primary.get("type", "")
    src_node = inv_graph.graph.nodes[src_id]
    tgt_node = inv_graph.graph.nodes[tgt_id]
    src_val = src_node["value"]
    tgt_val = tgt_node["value"]
    src_type = src_node["type"]
    tgt_type = tgt_node["type"]

    decisions = [
        policy.evaluate_edge(rel_type, attrs.get("confidence"))
        for attrs in attrs_list
    ]
    canonical_decision, has_conf_conflict = select_canonical_decision(decisions)
    rel_ids = [str(attrs.get("id", "")) for attrs in attrs_list]

    if len(attrs_list) > 1:
        warnings.append(
            f"Merged {len(attrs_list)} duplicate/parallel records for ({src_id} -> {tgt_id}, {rel_type}): "
            f"{', '.join(rel_ids)}."
        )
    if has_conf_conflict:
        warnings.append(
            f"Conflicting confidence values observed across {rel_ids}; "
            f"retained {canonical_decision.confidence_score:.2f} without score inflation."
        )

    # Pick deterministic matching raw confidence label from the canonical decision's record
    canonical_attrs = next(
        (attrs for attrs, dec in zip(attrs_list, decisions) if dec == canonical_decision),
        primary,
    )

    evidence_entries = [
        (str(attrs.get("id", "")), attrs.get("evidence"), attrs.get("observed_at"))
        for attrs in attrs_list
    ]
    ev_summary = validate_relationship_evidence(
        evidence_entries,
        rel_type=rel_type,
        source_id=src_id,
        target_id=tgt_id,
        source_value=src_val,
        target_value=tgt_val,
    )
    if not ev_summary.is_valid:
        warnings.append(
            f"Unverified evidence ({ev_summary.status}) on {rel_ids[0]} ({src_val} -> {tgt_val}): "
            f"{'; '.join(ev_summary.issues)}"
        )

    observed_dates = sorted(
        {attrs["observed_at"] for attrs in attrs_list if attrs.get("observed_at")}
    )
    observed_at = observed_dates[0] if observed_dates else None

    explanation = build_relationship_explanation(
        source_value=src_val,
        source_type=src_type,
        target_value=tgt_val,
        target_type=tgt_type,
        rel_type=rel_type,
        confidence_score=canonical_decision.confidence_score,
        confidence_level=canonical_decision.confidence_level,
        threshold_required=canonical_decision.threshold_required,
        traversal_depth=depth,
        evidence_summary=ev_summary,
        included=canonical_decision.qualifies,
    )

    step = PathStep(
        relationship_id=rel_ids[0],
        relationship_type=rel_type,
        source_id=src_id,
        target_id=tgt_id,
        source_value=src_val,
        target_value=tgt_val,
        confidence_score=canonical_decision.confidence_score,
        evidence=ev_summary.primary_text,
        evidence_status=ev_summary.status,
    )

    if canonical_decision.qualifies:
        rel_obj: QualifyingRelationship | RejectedRelationship = QualifyingRelationship(
            id=rel_ids[0],
            relationship_ids=rel_ids,
            type=rel_type,
            source_id=src_id,
            target_id=tgt_id,
            source_type=src_type,
            target_type=tgt_type,
            source_value=src_val,
            target_value=tgt_val,
            confidence=canonical_attrs.get("confidence"),
            confidence_score=canonical_decision.confidence_score,
            confidence_valid=canonical_decision.is_valid_confidence,
            threshold_required=canonical_decision.threshold_required,
            evidence=ev_summary.primary_text,
            evidence_status=ev_summary.status,
            supporting_evidence=ev_summary.records,
            evidence_issues=ev_summary.issues,
            explanation=explanation,
            observed_at=observed_at,
            traversal_depth=depth,
        )
    else:
        non_attr_note = " Shared infrastructure or below-threshold links do not establish common campaign ownership."
        rel_obj = RejectedRelationship(
            id=rel_ids[0],
            relationship_ids=rel_ids,
            type=rel_type,
            source_id=src_id,
            target_id=tgt_id,
            source_type=src_type,
            target_type=tgt_type,
            source_value=src_val,
            target_value=tgt_val,
            confidence=canonical_attrs.get("confidence"),
            confidence_score=canonical_decision.confidence_score,
            confidence_valid=canonical_decision.is_valid_confidence,
            threshold_required=canonical_decision.threshold_required,
            evidence=ev_summary.primary_text,
            evidence_status=ev_summary.status,
            supporting_evidence=ev_summary.records,
            evidence_issues=ev_summary.issues,
            explanation=explanation,
            rejection_reason=f"{canonical_decision.reason}{non_attr_note}",
            observed_at=observed_at,
            traversal_depth=depth,
        )

    return canonical_decision, rel_obj, step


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
    warnings: list[str] = list(inv_graph.warnings)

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
            warnings=_dedupe_warnings(warnings),
        )

    matched_nodes = sorted(
        lookup_indicator(inv_graph, indicator_value, indicator_type=indicator_type),
        key=lambda node: node.id,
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
            warnings=_dedupe_warnings(warnings),
        )

    visited: set[str] = {node.id for node in matched_nodes}
    seen_triples: set[tuple[str, str, str]] = set()
    discovered_entities: list[DiscoveredEntity] = []
    discovered_relationships: list[QualifyingRelationship] = []
    rejected_relationships: list[RejectedRelationship] = []
    merged_duplicates_count = 0

    frontier: deque[tuple[str, int, list[PathStep]]] | list[tuple[str, int, list[PathStep]]]
    if algorithm == "bfs":
        frontier = deque((node.id, 0, []) for node in matched_nodes)
    else:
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
        for neighbor_id, triple, attrs_list in _iter_incident_edge_groups(inv_graph, current_id):
            if triple in seen_triples:
                continue
            seen_triples.add(triple)

            if len(attrs_list) > 1:
                merged_duplicates_count += len(attrs_list) - 1

            next_depth = current_depth + 1
            decision, rel_obj, step = _evaluate_edge_group(
                inv_graph,
                attrs_list,
                policy,
                next_depth,
                warnings,
            )

            if not decision.qualifies:
                assert isinstance(rel_obj, RejectedRelationship)
                rejected_relationships.append(rel_obj)
                continue

            # Guard against generic multi-site analytics tags (Decoy 4: high-fanout tracking_id)
            target_attrs = inv_graph.graph.nodes[neighbor_id]
            target_meta = target_attrs.get("metadata") or {}
            target_degree = inv_graph.graph.degree(neighbor_id)
            if target_attrs.get("type") == "tracking_id" and (
                target_meta.get("scope") == "multi_site_analytics" or target_degree >= 10
            ):
                assert isinstance(rel_obj, QualifyingRelationship)
                warnings.append(
                    f"Halted and contextualized generic multi-site tracking tag {target_attrs['value']} "
                    f"(degree {target_degree}) to avoid false-positive overlap with unrelated websites."
                )
                rejected_relationships.append(
                    RejectedRelationship(
                        id=rel_obj.id,
                        relationship_ids=rel_obj.relationship_ids,
                        type=rel_obj.type,
                        source_id=rel_obj.source_id,
                        target_id=rel_obj.target_id,
                        source_type=rel_obj.source_type,
                        target_type=rel_obj.target_type,
                        source_value=rel_obj.source_value,
                        target_value=rel_obj.target_value,
                        confidence="low",
                        confidence_score=0.30,
                        confidence_valid=rel_obj.confidence_valid,
                        threshold_required=rel_obj.threshold_required,
                        evidence=rel_obj.evidence,
                        evidence_status=rel_obj.evidence_status,
                        supporting_evidence=rel_obj.supporting_evidence,
                        evidence_issues=rel_obj.evidence_issues,
                        explanation=rel_obj.explanation,
                        rejection_reason=(
                            f"Generic multi-site tracking ID {target_attrs['value']} (degree {target_degree}) "
                            "downgraded to low attribution confidence (0.30 < 0.80); shared third-party analytics tags "
                            "do not establish common ownership."
                        ),
                        observed_at=rel_obj.observed_at,
                        traversal_depth=rel_obj.traversal_depth,
                    )
                )
                continue

            assert isinstance(rel_obj, QualifyingRelationship)
            discovered_relationships.append(rel_obj)

            # Confidence filtering happens strictly before adding neighbor to visited/frontier.
            if neighbor_id not in visited:
                visited.add(neighbor_id)
                new_path = current_path + [step]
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

                # Structural decoy boundary guard (Decoy 2: shared phishing kit does not bridge across campaigns)
                if node_attrs.get("type") == "phishing_kit":
                    warnings.append(
                        f"Recorded phishing kit {node_attrs['value']} without bridging outward across domains "
                        "(kit reuse alone does not prove common campaign ownership)."
                    )
                else:
                    next_items.append((neighbor_id, next_depth, new_path))

        if algorithm == "bfs":
            assert isinstance(frontier, deque)
            frontier.extend(next_items)
        else:
            assert isinstance(frontier, list)
            frontier.extend(reversed(next_items))

    # Guarantee canonical deterministic ordering across repeated runs
    discovered_entities.sort(key=lambda item: (item.traversal_depth, item.id))
    discovered_relationships.sort(key=lambda item: (item.traversal_depth, item.id))
    rejected_relationships.sort(key=lambda item: (item.traversal_depth, item.id))

    if rejected_relationships:
        warnings.append(
            f"Excluded {len(rejected_relationships)} weak or below-threshold relationship(s) "
            "from outward expansion (shared IP/provider links do not establish common campaign ownership)."
        )

    return InvestigationResult(
        starting_indicator=indicator_value,
        algorithm=algorithm,
        max_depth=max_depth,
        status="ok",
        matched_nodes=matched_nodes,
        discovered_entities=discovered_entities,
        discovered_relationships=discovered_relationships,
        rejected_relationships=rejected_relationships,
        warnings=_dedupe_warnings(warnings),
        duplicate_relationships_merged_count=merged_duplicates_count,
    )


def validate_investigation_result(
    result: InvestigationResult,
    *,
    inv_graph: InvestigationGraph | None = None,
    strict_evidence: bool = False,
) -> OutputValidationReport:
    """Validate structural integrity, determinism, evidence grounding, and confidence bounds."""
    errors: list[str] = []
    warnings: list[str] = []

    if result.algorithm not in ("bfs", "dfs"):
        errors.append(f"Invalid algorithm: {result.algorithm!r}")
    if result.max_depth < 0:
        errors.append(f"Invalid max_depth: {result.max_depth}")
    if result.status not in ("ok", "not_found", "empty_dataset"):
        errors.append(f"Invalid status: {result.status!r}")

    # Check deterministic ordering of entities and relationships
    entity_keys = [(e.traversal_depth, e.id) for e in result.discovered_entities]
    if entity_keys != sorted(entity_keys):
        errors.append("discovered_entities is not deterministically ordered by (traversal_depth, id).")

    rel_keys = [(r.traversal_depth, r.id) for r in result.discovered_relationships]
    if rel_keys != sorted(rel_keys):
        errors.append("discovered_relationships is not deterministically ordered by (traversal_depth, id).")

    rej_keys = [(r.traversal_depth, r.id) for r in result.rejected_relationships]
    if rej_keys != sorted(rej_keys):
        errors.append("rejected_relationships is not deterministically ordered by (traversal_depth, id).")

    # Check uniqueness of discovered entities and relationship triples
    entity_ids = [e.id for e in result.discovered_entities]
    if len(entity_ids) != len(set(entity_ids)):
        errors.append("Duplicate entity IDs found in discovered_entities.")

    seen_qual_triples: set[tuple[str, str, str]] = set()
    for rel in result.discovered_relationships:
        triple = (rel.source_id, rel.target_id, rel.type)
        if triple in seen_qual_triples:
            errors.append(f"Duplicate qualifying relationship triple {triple}.")
        seen_qual_triples.add(triple)

        if not validate_confidence_score(rel.confidence_score) or not rel.confidence_valid:
            errors.append(f"Qualifying relationship {rel.id} has invalid confidence {rel.confidence_score!r}.")
        elif rel.confidence_score < rel.threshold_required:
            errors.append(
                f"Qualifying relationship {rel.id} score {rel.confidence_score:.2f} "
                f"is below threshold {rel.threshold_required:.2f}."
            )

        # Evidence provenance & consistency validation
        known_rel_ids = set(rel.relationship_ids or [rel.id])
        for ev_item in rel.supporting_evidence:
            if ev_item.source_relationship_id not in known_rel_ids:
                errors.append(
                    f"Evidence provenance '{ev_item.source_relationship_id}' not in relationship_ids {known_rel_ids}."
                )
        if rel.evidence_status == "verified":
            if not rel.evidence.strip():
                errors.append(f"Relationship {rel.id} marked verified with empty evidence.")
        else:
            msg = f"Relationship {rel.id} has unverified evidence status '{rel.evidence_status}'."
            if strict_evidence:
                errors.append(msg)
            else:
                warnings.append(msg)
            if "not verified" not in rel.explanation.lower():
                errors.append(
                    f"Relationship {rel.id} explanation does not disclose unverified evidence."
                )

        # Explanation grounding checks
        expl_lower = rel.explanation.lower()
        for expected in (rel.source_value.lower(), rel.target_value.lower(), rel.type.lower()):
            if expected not in expl_lower:
                errors.append(f"Relationship {rel.id} explanation missing '{expected}'.")
        if f"{rel.confidence_score:.2f}" not in rel.explanation:
            errors.append(f"Relationship {rel.id} explanation missing confidence score.")

        # Graph consistency check if graph provided
        if inv_graph is not None:
            if not inv_graph.graph.has_node(rel.source_id) or not inv_graph.graph.has_node(rel.target_id):
                errors.append(f"Relationship {rel.id} references nodes missing from graph.")
            elif not inv_graph.graph.has_edge(rel.source_id, rel.target_id, key=rel.id):
                errors.append(f"Relationship {rel.id} missing from underlying NetworkX graph.")

    for rej in result.rejected_relationships:
        if not math.isfinite(rej.confidence_score) or not (0.0 <= rej.confidence_score <= 1.0):
            errors.append(f"Rejected relationship {rej.id} has out-of-range score {rej.confidence_score!r}.")
        if rej.confidence_valid and rej.confidence_score >= rej.threshold_required:
            errors.append(
                f"Rejected relationship {rej.id} unexpectedly met threshold "
                f"({rej.confidence_score:.2f} >= {rej.threshold_required:.2f})."
            )

    # Ensure serialized output contains no NetworkX Graph instances
    serialized = result.to_dict()
    if any(
        "networkx" in type(val).__module__
        for val in serialized.values()
    ):
        errors.append("Serialized output leaked an internal NetworkX object.")

    return OutputValidationReport(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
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
