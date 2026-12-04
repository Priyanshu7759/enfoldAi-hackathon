"""Pydantic v2 schemas for synthetic datasets, pivot engine API, and case files."""

from __future__ import annotations

import ipaddress
import re
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Core Enums (Indicator Types, Confidence, Campaigns)
# ---------------------------------------------------------------------------


class IndicatorType(str, Enum):
    """Supported indicator categories in the synthetic cybercrime world."""

    DOMAIN = "domain"
    IP = "ip"
    UPI = "upi"
    PHONE = "phone"
    CERTIFICATE = "certificate"
    TRACKING_ID = "tracking_id"
    PHISHING_KIT = "phishing_kit"
    EMAIL = "email"
    PROVIDER = "provider"


SEEDABLE_INDICATOR_TYPES: set[IndicatorType] = {
    IndicatorType.DOMAIN,
    IndicatorType.UPI,
    IndicatorType.PHONE,
}


class RelationshipType(str, Enum):
    """Typed directed relationships aligned with backend/engine/policy.py."""

    USES_CERTIFICATE = "uses_certificate"
    USES_PHISHING_KIT = "uses_phishing_kit"
    CONTAINS_TRACKING_ID = "contains_tracking_id"
    REFERENCES_UPI = "references_upi"
    REFERENCES_PHONE = "references_phone"
    REFERENCES_EMAIL = "references_email"
    HOSTED_ON_IP = "hosted_on_ip"
    HOSTED_BY_PROVIDER = "hosted_by_provider"


class ConfidenceLevel(str, Enum):
    """Qualitative confidence tier paired with POLICY rules."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"


# ---------------------------------------------------------------------------
# Synthetic Data Safety Validation Helpers
# ---------------------------------------------------------------------------

_DOC_IP_NETWORKS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
_PHONE_RE = re.compile(r"^\+91-0000000\d{3}$")
_DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.example$")
_EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@([a-z0-9.-]+\.example)$")
_UPI_RE = re.compile(r"^[a-z0-9._-]+@upi\.example$")
_CERT_RE = re.compile(r"^CERT-\d{3,}$")
_TRACK_RE = re.compile(r"^TRACK-\d{3,}$")
_KIT_RE = re.compile(r"^KIT-[A-Z0-9_-]+$")


def validate_synthetic_indicator_value(indicator_type: IndicatorType, value: str) -> None:
    """Enforce synthetic safety constraints on indicator values."""
    if indicator_type == IndicatorType.DOMAIN:
        if not _DOMAIN_RE.match(value):
            raise ValueError(f"Domain '{value}' must be lowercase and end with '.example'")
    elif indicator_type == IndicatorType.IP:
        ip_obj = ipaddress.ip_address(value)
        if not any(ip_obj in net for net in _DOC_IP_NETWORKS):
            raise ValueError(
                f"IP '{value}' must belong to RFC 5737 documentation ranges "
                "(192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24)"
            )
    elif indicator_type == IndicatorType.PHONE:
        if not _PHONE_RE.match(value):
            raise ValueError(
                f"Phone '{value}' must use nonfunctional placeholder format '+91-0000000NNN'"
            )
    elif indicator_type == IndicatorType.UPI:
        if not _UPI_RE.match(value):
            raise ValueError(f"UPI ID '{value}' must match '<name>@upi.example'")
    elif indicator_type == IndicatorType.EMAIL:
        match = _EMAIL_RE.match(value)
        if not match or "upi" in match.group(1):
            raise ValueError(
                f"Email '{value}' must end with '.example' and domain must not contain 'upi'"
            )
    elif indicator_type == IndicatorType.CERTIFICATE:
        if not _CERT_RE.match(value):
            raise ValueError(f"Certificate '{value}' must match 'CERT-NNN'")
    elif indicator_type == IndicatorType.TRACKING_ID:
        if not _TRACK_RE.match(value):
            raise ValueError(f"Tracking ID '{value}' must match 'TRACK-NNN'")
    elif indicator_type == IndicatorType.PHISHING_KIT:
        if not _KIT_RE.match(value):
            raise ValueError(f"Phishing kit '{value}' must match 'KIT-<NAME>'")


# ---------------------------------------------------------------------------
# Dataset Schemas (data/world.json & data/relationships.json)
# ---------------------------------------------------------------------------


class IndicatorRecord(BaseModel):
    """Single digital indicator stored in data/world.json."""

    id: str = Field(..., examples=["IND-0001"])
    type: IndicatorType
    value: str = Field(..., examples=["echallan-pay-01.example"])
    first_seen: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_safety(self) -> IndicatorRecord:
        validate_synthetic_indicator_value(self.type, self.value)
        return self


class WorldDataset(BaseModel):
    """Root schema for data/world.json."""

    seed: int = 42
    indicators: list[IndicatorRecord]

    @model_validator(mode="after")
    def _validate_uniqueness(self) -> WorldDataset:
        ids = [ind.id for ind in self.indicators]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate indicator IDs found in world.json")
        vals = [ind.value for ind in self.indicators]
        if len(vals) != len(set(vals)):
            raise ValueError("Duplicate indicator values found in world.json")
        return self


class RelationshipRecord(BaseModel):
    """Single directed edge stored in data/relationships.json."""

    id: str = Field(..., examples=["REL-0001"])
    source: str
    target: str
    type: RelationshipType
    confidence: ConfidenceLevel
    evidence: str
    observed_at: datetime | None = None


class RelationshipsDataset(BaseModel):
    """Root schema for data/relationships.json."""

    seed: int = 42
    relationships: list[RelationshipRecord]

    @model_validator(mode="after")
    def _validate_uniqueness(self) -> RelationshipsDataset:
        ids = [rel.id for rel in self.relationships]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate relationship IDs found in relationships.json")
        return self


# ---------------------------------------------------------------------------
# Isolated Ground-Truth Answer Key Schema (evaluation/answer_key.json)
# ---------------------------------------------------------------------------


class DecoyEntry(BaseModel):
    """Single decoy category and its participating indicator values."""

    type: str
    indicators: list[str]


class AnswerKeyDataset(BaseModel):
    """Root schema for evaluation/answer_key.json."""

    seed: int = 42
    campaigns: dict[str, list[str]]
    legitimate: list[str]
    decoys: list[DecoyEntry]


# ---------------------------------------------------------------------------
# REST API Schemas – Health & Indicator Search
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """GET /api/v1/health response payload."""

    status: Literal["ok", "degraded"]
    dataset_loaded: bool
    total_indicators: int
    total_relationships: int
    supported_seed_types: list[IndicatorType]
    engine_ready: bool


class IndicatorSearchItem(BaseModel):
    """Compact search/autocomplete item for frontend indicator lookup."""

    id: str
    type: IndicatorType
    value: str
    first_seen: datetime | None = None


class IndicatorSearchResponse(BaseModel):
    """GET /api/v1/indicators/search response payload."""

    query: str
    total_matches: int
    results: list[IndicatorSearchItem]


# ---------------------------------------------------------------------------
# REST API Schemas – Part A: Pivot Engine
# ---------------------------------------------------------------------------


class PivotRequest(BaseModel):
    """POST /api/v1/investigations/pivot request body."""

    seed_value: str = Field(..., min_length=2, examples=["echallan-pay-01.example"])
    seed_type: IndicatorType | None = Field(
        default=None,
        description="Optional explicit type filter (domain, upi, or phone).",
    )
    max_depth: int = Field(default=4, ge=1, le=8)
    include_weak_context: bool = Field(
        default=True,
        description=(
            "Include 1-hop low/very_low contextual edges (e.g., shared IP/provider) "
            "without pivoting outward through them."
        ),
    )


class DiscoveredIndicator(BaseModel):
    """Indicator node returned in a Pivot Engine investigation."""

    id: str
    type: IndicatorType
    value: str
    first_seen: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    hop_distance: int = Field(..., ge=0)
    is_seed: bool = False
    highest_confidence: ConfidenceLevel
    connection_role: Literal["seed", "strong_pivot", "corroborating", "weak_context"]


class DiscoveredRelationship(BaseModel):
    """Relationship edge returned in a Pivot Engine investigation."""

    id: str
    source: str
    target: str
    source_value: str
    target_value: str
    type: RelationshipType
    confidence: ConfidenceLevel
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    pivot_traversed: bool
    is_weak_context: bool
    observed_at: datetime | None = None
    evidence: str


class ReasoningStep(BaseModel):
    """Single step in an explainable pivot path."""

    from_indicator_id: str
    from_value: str
    relationship_type: RelationshipType
    to_indicator_id: str
    to_value: str
    confidence: ConfidenceLevel
    reason: str


class ReasoningChain(BaseModel):
    """Full human-readable path from seed indicator to a discovered node."""

    target_indicator_id: str
    target_value: str
    target_type: IndicatorType
    hop_count: int
    path_confidence: ConfidenceLevel
    steps: list[ReasoningStep]


class GraphNodeDTO(BaseModel):
    """React Flow-compatible graph node representation."""

    id: str
    type: IndicatorType
    label: str
    is_seed: bool = False
    hop_distance: int
    confidence: ConfidenceLevel
    connection_role: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeDTO(BaseModel):
    """React Flow-compatible graph edge representation."""

    id: str
    source: str
    target: str
    type: RelationshipType
    label: str
    confidence: ConfidenceLevel
    confidence_score: float
    is_weak_context: bool
    pivot_traversed: bool


class InvestigationGraphDTO(BaseModel):
    """Graph payload for frontend React Flow & PDF rendering."""

    nodes: list[GraphNodeDTO]
    edges: list[GraphEdgeDTO]


class InvestigationSummaryStats(BaseModel):
    """Aggregated counts for an investigation response."""

    total_discovered_indicators: int
    total_discovered_relationships: int
    indicators_by_type: dict[str, int]
    relationships_by_confidence: dict[str, int]
    weak_context_nodes_count: int
    suppressed_weak_expansions_count: int


class PivotInvestigationResponse(BaseModel):
    """POST /api/v1/investigations/pivot response body."""

    investigation_id: str
    created_at: datetime
    execution_time_ms: float
    seed_indicator: DiscoveredIndicator
    summary_stats: InvestigationSummaryStats
    indicators: list[DiscoveredIndicator]
    relationships: list[DiscoveredRelationship]
    reasoning_chains: list[ReasoningChain]
    graph: InvestigationGraphDTO
    contextual_warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# REST API Schemas – Part C: Automated Case File Generation & Exports
# ---------------------------------------------------------------------------


class GenerateReportRequest(BaseModel):
    """POST /api/v1/reports/generate request body."""

    investigation_id: str | None = Field(
        default=None,
        description="Existing investigation_id from /investigations/pivot (preferred).",
    )
    seed_value: str | None = Field(
        default=None,
        description="Optional fallback: run pivot + generate report in one call if investigation_id is omitted.",
    )
    seed_type: IndicatorType | None = None
    investigator_note: str | None = Field(
        default=None,
        max_length=500,
        description="Optional case reference note (treated strictly as untrusted descriptive data).",
    )

    @model_validator(mode="after")
    def _validate_target(self) -> GenerateReportRequest:
        if not self.investigation_id and not self.seed_value:
            raise ValueError("Either investigation_id or seed_value must be provided")
        return self


class CaseFileOverview(BaseModel):
    """Section B: Structured overview metadata."""

    case_id: str
    investigation_id: str
    generated_at: datetime
    seed_indicator_value: str
    seed_indicator_type: IndicatorType
    total_discovered_indicators: int
    total_discovered_relationships: int
    discovered_categories: list[IndicatorType]
    overall_assessment_confidence: ConfidenceLevel


class EvidenceTableRow(BaseModel):
    """Section C: Traceable row in the evidence & indicator table."""

    indicator_id: str
    indicator_value: str
    indicator_type: IndicatorType
    relationship_summary: str
    confidence: ConfidenceLevel
    confidence_score: float
    evidence_strength_group: Literal["strong_technical", "corroborating", "weak_contextual"]


class RelationshipAnalysisItem(BaseModel):
    """Section D: Plain-language infrastructure relationship chain."""

    chain_title: str
    narrative: str
    confidence: ConfidenceLevel
    hop_count: int


class TimelineEvent(BaseModel):
    """Section F: Chronological event grounded strictly in dataset timestamps."""

    event_date: datetime | None = None
    date_label: str
    indicator_id: str
    indicator_value: str
    indicator_type: IndicatorType
    event_description: str
    source_record_id: str


class RecommendedAction(BaseModel):
    """Section G: Evidence-backed recommended action for investigators."""

    action_id: str
    priority: Literal["high", "medium", "low"]
    target_recipient: str
    action_title: str
    rationale: str
    supporting_indicator_ids: list[str]


class ConfidenceAndLimitations(BaseModel):
    """Section H: Explicit confidence breakdown and evidentiary boundaries."""

    strong_evidence_summary: list[str]
    weak_contextual_summary: list[str]
    unverified_or_missing_data: list[str]
    analytical_limitations: list[str]


class CaseFileReport(BaseModel):
    """Unified Case File schema powering UI preview, JSON export, and PDF export."""

    schema_version: str = "1.0.0"
    overview: CaseFileOverview
    executive_summary: str
    evidence_table: list[EvidenceTableRow]
    relationship_analysis: list[RelationshipAnalysisItem]
    investigation_graph: InvestigationGraphDTO
    timeline: list[TimelineEvent]
    recommended_actions: list[RecommendedAction]
    confidence_and_limitations: ConfidenceAndLimitations
    export_links: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error_code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
