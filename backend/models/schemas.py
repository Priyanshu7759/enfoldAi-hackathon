"""Pydantic v2 schemas for synthetic datasets, pivot engine API, and case files."""

from __future__ import annotations

import ipaddress
import re
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Core Enums (Indicator Types, Relationship Types, Confidence, Campaigns)
# ---------------------------------------------------------------------------


class IndicatorType(str, Enum):
    """Supported indicator categories in the synthetic cybercrime world."""

    DOMAIN = "domain"
    IP_ADDRESS = "ip_address"
    UPI_ID = "upi_id"
    PHONE_NUMBER = "phone_number"
    SSL_CERTIFICATE = "ssl_certificate"
    TRACKING_ID = "tracking_id"
    PHISHING_KIT = "phishing_kit"
    EMAIL = "email"
    HOSTING_PROVIDER = "hosting_provider"


SEEDABLE_INDICATOR_TYPES: set[IndicatorType] = {
    IndicatorType.DOMAIN,
    IndicatorType.UPI_ID,
    IndicatorType.PHONE_NUMBER,
}


class IndicatorStatus(str, Enum):
    """Neutral operational status (never encodes scam/legitimate truth)."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    SINKHOLED = "sinkholed"
    OBSERVED = "observed"


class RelationshipType(str, Enum):
    """Typed directed relationships between synthetic indicators."""

    USES_CERTIFICATE = "USES_CERTIFICATE"
    USES_PHISHING_KIT = "USES_PHISHING_KIT"
    CONTAINS_TRACKING_ID = "CONTAINS_TRACKING_ID"
    REFERENCES_UPI = "REFERENCES_UPI"
    REFERENCES_PHONE = "REFERENCES_PHONE"
    REFERENCES_EMAIL = "REFERENCES_EMAIL"
    REDIRECTS_TO = "REDIRECTS_TO"
    HOSTED_ON_IP = "HOSTED_ON_IP"
    OPERATED_BY_PROVIDER = "OPERATED_BY_PROVIDER"
    SHARES_COMMON_SERVICE = "SHARES_COMMON_SERVICE"


class ConfidenceLevel(str, Enum):
    """Qualitative confidence tier paired with numeric confidence_score."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"


class ScamCategory(str, Enum):
    """Planted scam campaign categories (used strictly in evaluation)."""

    FAKE_ECHALLAN = "fake_echallan"
    FAKE_BANK_KYC = "fake_bank_kyc"
    FAKE_COURIER = "fake_courier"
    TASK_JOB_SCAM = "task_job_scam"
    FAKE_LOAN_APP = "fake_loan_app"


class DecoyType(str, Enum):
    """Decoy infrastructure classification (used strictly in evaluation)."""

    NONE = "none"
    SHARED_HOSTING = "shared_hosting"
    SHARED_PHISHING_KIT = "shared_phishing_kit"
    SHARED_INFRASTRUCTURE_PROVIDER = "shared_infrastructure_provider"
    COMMON_TRACKING_SERVICE = "common_tracking_service"
    COMMON_CA = "common_ca"


# ---------------------------------------------------------------------------
# Synthetic Data Safety Validation Helpers
# ---------------------------------------------------------------------------

_DOC_IP_NETWORKS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
_PHONE_RE = re.compile(r"^\+91-000000\d{4}$")
_DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.example$")
_EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@[a-z0-9.-]+\.example$")
_UPI_RE = re.compile(r"^[a-z0-9._-]+@[a-z0-9.-]+\.example$")


def validate_synthetic_indicator_value(indicator_type: IndicatorType, value: str) -> None:
    """Enforce Section 3.6 synthetic safety constraints on indicator values."""
    if indicator_type == IndicatorType.DOMAIN:
        if not _DOMAIN_RE.match(value):
            raise ValueError(f"Domain '{value}' must be lowercase and end with '.example'")
    elif indicator_type == IndicatorType.IP_ADDRESS:
        ip_obj = ipaddress.ip_address(value)
        if not any(ip_obj in net for net in _DOC_IP_NETWORKS):
            raise ValueError(
                f"IP '{value}' must belong to RFC 5737 documentation ranges "
                "(192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24)"
            )
    elif indicator_type == IndicatorType.PHONE_NUMBER:
        if not _PHONE_RE.match(value):
            raise ValueError(
                f"Phone '{value}' must use nonfunctional placeholder format '+91-000000XXXX'"
            )
    elif indicator_type == IndicatorType.UPI_ID:
        if not _UPI_RE.match(value):
            raise ValueError(f"UPI ID '{value}' must use a synthetic '.example' handle")
    elif indicator_type == IndicatorType.EMAIL:
        if not _EMAIL_RE.match(value):
            raise ValueError(f"Email '{value}' must end with '.example'")


# ---------------------------------------------------------------------------
# Dataset Schemas (data/world.json & data/relationships.json)
# ---------------------------------------------------------------------------


class IndicatorRecord(BaseModel):
    """Single digital indicator stored in data/world.json."""

    id: str = Field(..., examples=["IND-DOM-001"])
    type: IndicatorType
    value: str = Field(..., examples=["echallan-pay.example"])
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    status: IndicatorStatus = IndicatorStatus.ACTIVE
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_safety(self) -> IndicatorRecord:
        validate_synthetic_indicator_value(self.type, self.value)
        if self.first_seen and self.last_seen and self.last_seen < self.first_seen:
            raise ValueError(f"last_seen cannot precede first_seen on {self.id}")
        return self


class WorldDataset(BaseModel):
    """Root schema for data/world.json."""

    schema_version: str = "1.0.0"
    dataset_type: Literal["sample", "full"] = "sample"
    generated_at: datetime
    random_seed: int = 42
    safety_policy: str = "synthetic_only_rfc5737_rfc2606"
    indicator_count: int
    indicators: list[IndicatorRecord]

    @model_validator(mode="after")
    def _validate_counts_and_uniqueness(self) -> WorldDataset:
        if len(self.indicators) != self.indicator_count:
            raise ValueError("indicator_count does not match len(indicators)")
        ids = [ind.id for ind in self.indicators]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate indicator IDs found in world.json")
        return self


class RelationshipEvidence(BaseModel):
    """Traceable supporting evidence attached to every edge."""

    summary: str
    observation_source: str
    artifact_ref: str
    matching_attribute: str | None = None


class RelationshipRecord(BaseModel):
    """Single directed edge stored in data/relationships.json."""

    id: str = Field(..., examples=["REL-001"])
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    confidence_level: ConfidenceLevel
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    pivot_eligible: bool = True
    observed_at: datetime | None = None
    evidence: RelationshipEvidence


class RelationshipsDataset(BaseModel):
    """Root schema for data/relationships.json."""

    schema_version: str = "1.0.0"
    generated_at: datetime
    relationship_count: int
    relationships: list[RelationshipRecord]

    @model_validator(mode="after")
    def _validate_counts(self) -> RelationshipsDataset:
        if len(self.relationships) != self.relationship_count:
            raise ValueError("relationship_count does not match len(relationships)")
        ids = [rel.id for rel in self.relationships]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate relationship IDs found in relationships.json")
        return self


# ---------------------------------------------------------------------------
# Isolated Ground-Truth Answer Key Schema (evaluation/answer_key.json)
# ---------------------------------------------------------------------------


class CampaignDefinition(BaseModel):
    """Planted hidden scam campaign metadata (evaluation only)."""

    campaign_id: str
    name: str
    scam_category: ScamCategory
    description: str
    indicator_ids: list[str]


class IndicatorTruth(BaseModel):
    """Ground-truth label for a single indicator (evaluation only)."""

    value: str
    classification: Literal["scam_campaign", "legitimate_decoy", "shared_infrastructure"]
    campaign_id: str | None = None
    decoy_type: DecoyType = DecoyType.NONE
    notes: str = ""


class AnswerKeyDataset(BaseModel):
    """Root schema for evaluation/answer_key.json."""

    schema_version: str = "1.0.0"
    generated_at: datetime
    warning: str = "GROUND TRUTH EVALUATION ONLY. Never access from operational backend."
    campaigns: list[CampaignDefinition]
    indicator_truth: dict[str, IndicatorTruth]


# ---------------------------------------------------------------------------
# REST API Schemas – Health & Indicator Search
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """GET /api/v1/health response payload."""

    status: Literal["ok", "degraded"]
    dataset_loaded: bool
    dataset_type: Literal["sample", "full"] | None = None
    total_indicators: int
    total_relationships: int
    supported_seed_types: list[IndicatorType]
    engine_ready: bool


class IndicatorSearchItem(BaseModel):
    """Compact search/autocomplete item for frontend indicator lookup."""

    id: str
    type: IndicatorType
    value: str
    status: IndicatorStatus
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

    seed_value: str = Field(..., min_length=2, examples=["echallan-pay.example"])
    seed_type: IndicatorType | None = Field(
        default=None,
        description="Optional explicit type filter (domain, upi_id, or phone_number).",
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
    status: IndicatorStatus
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    hop_distance: int = Field(..., ge=0)
    is_seed: bool = False
    highest_confidence_level: ConfidenceLevel
    highest_confidence_score: float = Field(..., ge=0.0, le=1.0)
    connection_role: Literal["seed", "strong_pivot", "corroborating", "weak_context"]


class DiscoveredRelationship(BaseModel):
    """Relationship edge returned in a Pivot Engine investigation."""

    id: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    relationship_type: RelationshipType
    confidence_level: ConfidenceLevel
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    pivot_traversed: bool
    is_weak_context: bool
    observed_at: datetime | None = None
    explanation: str
    evidence: RelationshipEvidence


class ReasoningStep(BaseModel):
    """Single step in an explainable pivot path."""

    from_indicator_id: str
    from_value: str
    relationship_type: RelationshipType
    to_indicator_id: str
    to_value: str
    confidence_level: ConfidenceLevel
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
    confidence_level: ConfidenceLevel
    connection_role: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeDTO(BaseModel):
    """React Flow-compatible graph edge representation."""

    id: str
    source: str
    target: str
    relationship_type: RelationshipType
    label: str
    confidence_level: ConfidenceLevel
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
    confidence_level: ConfidenceLevel
    confidence_score: float
    evidence_strength_group: Literal["strong_technical", "corroborating", "weak_contextual"]
    artifact_ref: str


class RelationshipAnalysisItem(BaseModel):
    """Section D: Plain-language infrastructure relationship chain."""

    chain_title: str
    narrative: str
    confidence_level: ConfidenceLevel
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
