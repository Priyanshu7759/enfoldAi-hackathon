"""Canonical evidence contract and completeness auditor for Part C Case File generation.

This module defines the normalized evidence bundle expected by the report
generator and provides a read-only auditor to verify whether a dataset
contains sufficient evidence to generate all Case File sections (A-H).

Operational rule: never imports or accesses ``evaluation/answer_key.json``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from backend.models.schemas import ConfidenceLevel, IndicatorCategory, RelationshipType


# ---------------------------------------------------------------------------
# Normalized Evidence Contract Consumed by the Report Generator
# ---------------------------------------------------------------------------


DEFAULT_POLICY_SCORES: Dict[str, float] = {
    "uses_certificate": 0.90,
    "uses_phishing_kit": 0.85,
    "contains_tracking_id": 0.88,
    "references_upi": 0.92,
    "references_phone": 0.84,
    "references_email": 0.75,
    "hosted_on_ip": 0.30,
    "hosted_by_provider": 0.15,
    "uses_hosting_provider": 0.15,
}

WEAK_CONTEXT_REL_TYPES: frozenset[str] = frozenset(
    {"hosted_on_ip", "hosted_by_provider", "uses_hosting_provider"}
)

ACTION_EVIDENCE_RULES: Dict[str, Dict[str, str]] = {
    "upi_id": {
        "recipient": "Relevant Bank / PSP Fraud & Payment Investigation Team",
        "action": "Review and preserve transaction metadata for the referenced synthetic UPI identifier.",
        "priority": "High",
    },
    "domain": {
        "recipient": "Cybercrime Nodal Cell / Domain Takedown Authority",
        "action": "Evaluate connected suspicious domains sharing high-confidence fingerprints for takedown review.",
        "priority": "High",
    },
    "ip_address": {
        "recipient": "Hosting Infrastructure Provider Abuse Desk",
        "action": "Share contextual abuse notice for hosting IP while noting shared hosting alone is non-attributable.",
        "priority": "Contextual",
    },
    "phishing_kit": {
        "recipient": "Digital Forensics & Threat Intelligence Unit",
        "action": "Preserve phishing kit template fingerprints and page artifacts for cross-case technical correlation.",
        "priority": "Medium",
    },
    "phone_number": {
        "recipient": "Telecom / Cybercrime Verification Desk",
        "action": "Log associated contact number as a corroborating investigative indicator for verification.",
        "priority": "Medium",
    },
}

REPORT_SECTION_EVIDENCE_REQUIREMENTS: Dict[str, List[str]] = {
    "A_executive_summary": [
        "seed_indicator.value",
        "seed_indicator.category",
        "discovered_indicators[].category",
        "relationships[].confidence_level",
        "expansion_boundaries",
    ],
    "B_investigation_overview": [
        "investigation_id",
        "investigated_at",
        "seed_indicator.value",
        "seed_indicator.category",
        "discovered_indicators",
        "relationships",
    ],
    "C_evidence_table": [
        "discovered_indicators[].id",
        "discovered_indicators[].value",
        "relationships[].id",
        "relationships[].evidence",
        "relationships[].confidence_level",
        "relationships[].confidence_score",
        "relationships[].is_weak_context",
    ],
    "D_relationship_analysis": [
        "reasoning_chains",
        "relationships[].plain_language_reason",
        "relationships[].pivot_followed",
        "expansion_boundaries",
    ],
    "E_investigation_graph": [
        "graph.nodes[].id",
        "graph.nodes[].category",
        "graph.nodes[].is_seed",
        "graph.edges[].confidence_level",
        "graph.edges[].pivot_followed",
    ],
    "F_timeline": [
        "discovered_indicators[].first_seen",
        "relationships[].observed_at",
    ],
    "G_recommended_actions": [
        "discovered_indicators[].id",
        "discovered_indicators[].category",
        "relationships[].confidence_level",
    ],
    "H_limitations_and_confidence": [
        "relationships[].is_weak_context",
        "expansion_boundaries",
        "discovered_indicators[].first_seen",
    ],
}


class NormalizedEvidenceIndicator(BaseModel):
    """Canonical indicator evidence record required by Part C report modules."""

    id: str
    category: IndicatorCategory
    value: str
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    hop_distance: int = Field(..., ge=0)
    is_seed: bool = False
    highest_confidence: ConfidenceLevel
    connection_role: Literal["seed", "strong_pivot", "corroborating", "weak_context"]
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NormalizedEvidenceRelationship(BaseModel):
    """Canonical relationship evidence record required by Part C report modules."""

    id: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    source_category: IndicatorCategory
    target_category: IndicatorCategory
    relationship_type: RelationshipType
    confidence_level: ConfidenceLevel
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    is_weak_context: bool
    pivot_followed: bool
    evidence: str
    plain_language_reason: str
    observed_at: Optional[str] = None


class EvidenceAuditSummary(BaseModel):
    """Result of auditing a dataset's readiness for automated Case File generation."""

    total_indicators: int
    total_relationships: int
    missing_evidence_count: int
    missing_indicator_dates_count: int
    missing_relationship_dates_count: int
    indicators_without_metadata_count: int
    strong_relationships_count: int
    weak_contextual_relationships_count: int
    report_ready: bool
    gaps_detected: List[str] = Field(default_factory=list)


def _normalize_category(raw: str) -> str:
    alias = {
        "ip": "ip_address",
        "upi": "upi_id",
        "phone": "phone_number",
        "certificate": "ssl_certificate",
        "ssl_cert": "ssl_certificate",
        "provider": "hosting_provider",
    }
    return alias.get(raw, raw)


def audit_dataset_evidence(
    world_data: Dict[str, Any],
    relationships_data: Dict[str, Any],
) -> EvidenceAuditSummary:
    """Audit world + relationship records for Part C report evidence sufficiency."""
    indicators = world_data.get("indicators", [])
    relationships = relationships_data.get("relationships", [])

    missing_evidence = 0
    missing_rel_dates = 0
    missing_ind_dates = 0
    no_meta = 0
    strong_count = 0
    weak_count = 0
    has_numeric_score = True
    has_explanation = True

    for ind in indicators:
        if ind.get("first_seen") is None:
            missing_ind_dates += 1
        if not ind.get("metadata"):
            no_meta += 1

    for rel in relationships:
        ev = (rel.get("evidence") or "").strip()
        if not ev:
            missing_evidence += 1
        if rel.get("observed_at") is None:
            missing_rel_dates += 1
        if "confidence_score" not in rel:
            has_numeric_score = False
        if not (rel.get("explanation") or "").strip():
            has_explanation = False

        rtype = rel.get("relationship_type") or rel.get("type") or ""
        if rtype in WEAK_CONTEXT_REL_TYPES:
            weak_count += 1
        else:
            strong_count += 1

    gaps: List[str] = []
    if missing_evidence > 0:
        gaps.append(f"{missing_evidence} relationships lack an evidence string.")
    if not has_numeric_score:
        gaps.append(
            "Raw relationships omit numeric confidence_score; Report Generator must obtain scores from Pivot Engine policy."
        )
    if not has_explanation:
        gaps.append(
            "Raw relationships omit plain-language explanation; Report Generator must synthesize explanations deterministically."
        )
    if missing_ind_dates > 0 or missing_rel_dates > 0:
        gaps.append(
            f"Dataset contains {missing_ind_dates} indicators and {missing_rel_dates} relationships with null timestamps; Section F must label these 'Date not available in dataset'."
        )
    if no_meta > 0:
        gaps.append(
            f"{no_meta} indicators have empty metadata; Section A/C must handle empty metadata gracefully."
        )

    categories_present = {
        _normalize_category(i.get("category") or i.get("type") or "")
        for i in indicators
    }
    if not {"domain", "upi_id", "phone_number"}.issubset(categories_present):
        gaps.append("Dataset does not cover all three required seed categories (domain, upi_id, phone_number).")

    report_ready = (
        len(indicators) > 0
        and len(relationships) > 0
        and missing_evidence == 0
        and strong_count > 0
        and weak_count > 0
    )

    return EvidenceAuditSummary(
        total_indicators=len(indicators),
        total_relationships=len(relationships),
        missing_evidence_count=missing_evidence,
        missing_indicator_dates_count=missing_ind_dates,
        missing_relationship_dates_count=missing_rel_dates,
        indicators_without_metadata_count=no_meta,
        strong_relationships_count=strong_count,
        weak_contextual_relationships_count=weak_count,
        report_ready=report_ready,
        gaps_detected=gaps,
    )
