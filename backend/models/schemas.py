"""Pydantic models for API requests, responses, Pivot Engine outputs, and Case Files."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class IndicatorCategory(str, Enum):
    DOMAIN = "domain"
    IP_ADDRESS = "ip_address"
    UPI_ID = "upi_id"
    PHONE_NUMBER = "phone_number"
    SSL_CERTIFICATE = "ssl_certificate"
    TRACKING_ID = "tracking_id"
    PHISHING_KIT = "phishing_kit"
    EMAIL = "email"
    HOSTING_PROVIDER = "hosting_provider"


class SeedInputCategory(str, Enum):
    DOMAIN = "domain"
    UPI_ID = "upi_id"
    PHONE_NUMBER = "phone_number"


class ConfidenceLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    VERY_LOW = "Very Low"


class RelationshipType(str, Enum):
    USES_CERTIFICATE = "uses_certificate"
    HOSTED_ON_IP = "hosted_on_ip"
    USES_PHISHING_KIT = "uses_phishing_kit"
    CONTAINS_TRACKING_ID = "contains_tracking_id"
    REFERENCES_UPI = "references_upi"
    REFERENCES_PHONE = "references_phone"
    REFERENCES_EMAIL = "references_email"
    USES_HOSTING_PROVIDER = "uses_hosting_provider"


# ---------------------------------------------------------------------------
# Core Dataset / Indicator / Relationship Models
# ---------------------------------------------------------------------------


class IndicatorRecord(BaseModel):
    id: str = Field(..., description="Unique internal ID, e.g. IND-DOM-001")
    category: IndicatorCategory
    value: str = Field(..., description="Fictional indicator value")
    first_seen: Optional[str] = Field(
        default=None,
        description="ISO-8601 date or timestamp observed in the synthetic dataset",
    )
    last_seen: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RelationshipRecord(BaseModel):
    id: str = Field(..., description="Unique relationship ID, e.g. REL-001")
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    confidence_level: ConfidenceLevel
    evidence: str = Field(..., description="Traceable technical evidence string")
    explanation: str = Field(..., description="Plain-language explanation of the link")
    observed_at: Optional[str] = Field(
        default=None, description="ISO-8601 date when relationship was recorded"
    )


# ---------------------------------------------------------------------------
# API Request Models
# ---------------------------------------------------------------------------


class InvestigateRequest(BaseModel):
    indicator_value: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Seed domain, UPI ID, or phone number to investigate",
        examples=["echallan-pay.example"],
    )
    indicator_category: Optional[SeedInputCategory] = Field(
        default=None,
        description="Optional explicit category; auto-detected if omitted",
    )
    max_depth: int = Field(
        default=4,
        ge=1,
        le=8,
        description="Maximum pivot hop depth for strong/medium relationships",
    )
    include_weak_context: bool = Field(
        default=True,
        description="Include 1-hop weak relationships (e.g. shared IP) as non-expanding context",
    )


class CaseFileGenerateRequest(BaseModel):
    investigation_id: Optional[str] = Field(
        default=None,
        description="Existing investigation ID to reuse cached Pivot Engine output",
    )
    indicator_value: Optional[str] = Field(
        default=None,
        description="Optional seed indicator if investigation_id is not provided",
    )
    indicator_category: Optional[SeedInputCategory] = None
    investigator_note: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional intake note (treated strictly as untrusted descriptive data)",
    )
    include_graph_snapshot: bool = Field(
        default=True,
        description="Include serialized graph layout and visual legend for PDF/UI rendering",
    )


# ---------------------------------------------------------------------------
# Pivot Engine Response Models
# ---------------------------------------------------------------------------


class DiscoveredIndicator(BaseModel):
    id: str
    category: IndicatorCategory
    value: str
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    hop_distance: int = Field(..., ge=0)
    is_seed: bool = False
    max_path_confidence: ConfidenceLevel
    attribution_note: str = Field(
        ...,
        description="Distinguishes strong technical correlation from weak contextual overlap",
    )


class DiscoveredRelationship(BaseModel):
    id: str
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    source_category: IndicatorCategory
    target_category: IndicatorCategory
    relationship_type: RelationshipType
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    confidence_level: ConfidenceLevel
    evidence: str
    explanation: str
    pivot_followed: bool = Field(
        ...,
        description="True if traversal expanded past this edge; False if halted as weak context",
    )
    observed_at: Optional[str] = None


class GraphNode(BaseModel):
    id: str
    label: str
    category: IndicatorCategory
    is_seed: bool = False
    hop_distance: int = 0
    confidence_level: ConfidenceLevel
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: RelationshipType
    confidence_level: ConfidenceLevel
    confidence_score: float
    pivot_followed: bool
    label: str
    evidence: str


class InvestigationGraph(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]


class InvestigationStats(BaseModel):
    total_discovered_indicators: int
    total_relationships: int
    strong_relationships_count: int
    weak_contextual_count: int
    categories_breakdown: Dict[str, int]
    execution_time_ms: float


class InvestigationResponse(BaseModel):
    investigation_id: str
    investigated_at: datetime
    seed_indicator: DiscoveredIndicator
    discovered_indicators: List[DiscoveredIndicator]
    relationships: List[DiscoveredRelationship]
    graph: InvestigationGraph
    summary_stats: InvestigationStats
    expansion_boundaries: List[str] = Field(
        default_factory=list,
        description="Notes explaining where traversal stopped to avoid weak-link over-expansion",
    )


# ---------------------------------------------------------------------------
# Case File & Report Section Models (Sections A - H)
# ---------------------------------------------------------------------------


class ExecutiveSummarySection(BaseModel):
    headline: str
    plain_language_summary: str
    seed_description: str
    key_fingerprints_found: List[str]
    overall_assessment: str
    key_limitation_note: str


class InvestigationOverviewSection(BaseModel):
    case_id: str
    investigation_id: str
    seed_indicator: str
    seed_category: IndicatorCategory
    investigation_datetime: datetime
    total_discovered_indicators: int
    total_discovered_relationships: int
    infrastructure_categories: Dict[str, int]
    overall_confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    investigator_note: Optional[str] = None


class EvidenceTableRow(BaseModel):
    indicator_id: str
    indicator_value: str
    category: IndicatorCategory
    relationship_type: RelationshipType
    evidence_summary: str
    supporting_relationship_id: str
    confidence_level: ConfidenceLevel
    confidence_score: float
    is_weak_context: bool = False
    classification: str = Field(
        ..., description="e.g. Strong Technical Match or Weak Contextual Overlap"
    )


class RelationshipChainStep(BaseModel):
    step_number: int
    from_indicator: str
    from_category: IndicatorCategory
    relationship_type: RelationshipType
    to_indicator: str
    to_category: IndicatorCategory
    confidence_level: ConfidenceLevel
    plain_language_explanation: str
    evidence: str


class RelationshipAnalysisSection(BaseModel):
    narrative: str
    pivot_chains: List[RelationshipChainStep]
    weak_contextual_links_summary: str


class InvestigationGraphSection(BaseModel):
    graph: InvestigationGraph
    category_legend: Dict[str, str]
    visual_caption: str


class TimelineEvent(BaseModel):
    event_date: Optional[str] = None
    date_status: str = Field(
        ..., description="'recorded' or 'Date not available in dataset'"
    )
    indicator_id: str
    indicator_value: str
    event_description: str
    supporting_record_id: str


class RecommendedActionItem(BaseModel):
    action_id: str
    finding_basis: str
    recommended_action: str
    suggested_recipient: str
    priority: str = Field(..., description="High, Medium, or Contextual")
    supporting_indicator_ids: List[str]


class LimitationsAndConfidenceSection(BaseModel):
    indicators_discovered_summary: str
    strong_evidence_summary: str
    weak_evidence_summary: str
    unverified_information: List[str]
    non_attributable_conclusions: List[str]


class CaseFileReport(BaseModel):
    schema_version: str = "1.0.0"
    synthetic_world_notice: str = (
        "Generated strictly from fictional synthetic dataset records. "
        "No real individuals, live infrastructure, or external lookups were used."
    )
    executive_summary: ExecutiveSummarySection
    investigation_overview: InvestigationOverviewSection
    evidence_table: List[EvidenceTableRow]
    relationship_analysis: RelationshipAnalysisSection
    investigation_graph: InvestigationGraphSection
    timeline: List[TimelineEvent]
    recommended_actions: List[RecommendedActionItem]
    limitations_and_confidence: LimitationsAndConfidenceSection


class CaseFileResponse(BaseModel):
    case_id: str
    investigation_id: str
    generated_at: datetime
    export_urls: Dict[str, str]
    case_file: CaseFileReport


# ---------------------------------------------------------------------------
# Supporting Lookup / Health / Error Models
# ---------------------------------------------------------------------------


class IndicatorSearchItem(BaseModel):
    id: str
    category: IndicatorCategory
    value: str
    first_seen: Optional[str] = None


class IndicatorSearchResponse(BaseModel):
    query: str
    total_matches: int
    results: List[IndicatorSearchItem]


class IndicatorDetailResponse(BaseModel):
    indicator: IndicatorRecord
    direct_relationships: List[DiscoveredRelationship]


class HealthResponse(BaseModel):
    status: str
    dataset_loaded: bool
    total_indicators: int
    total_relationships: int
    supported_seed_categories: List[SeedInputCategory]


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime
