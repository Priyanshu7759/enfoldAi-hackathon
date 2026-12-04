"""Pydantic request and response schemas shared across Backend, Pivot Engine, Case File Generator, and Frontend."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class IndicatorType(str, Enum):
    DOMAIN = "domain"
    IP_ADDRESS = "ip_address"
    UPI_ID = "upi_id"
    PHONE = "phone"
    SSL_CERT = "ssl_cert"
    TRACKING_ID = "tracking_id"
    PHISHING_KIT = "phishing_kit"
    EMAIL = "email"
    HOSTING_PROVIDER = "hosting_provider"


class SeedIndicatorType(str, Enum):
    DOMAIN = "domain"
    UPI_ID = "upi_id"
    PHONE = "phone"


class ConfidenceLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    VERY_LOW = "Very Low"


class IndicatorRecord(BaseModel):
    id: str = Field(..., description="Unique internal indicator ID, e.g., IND-001")
    type: IndicatorType
    value: str = Field(..., description="Fictional indicator value, e.g., echallan-pay.example")
    label: str = Field(..., description="Human-readable label for UI & reports")
    first_seen: Optional[str] = Field(None, description="ISO-8601 date/timestamp when first recorded in synthetic world")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DiscoveredIndicator(IndicatorRecord):
    hop_distance: int = Field(..., ge=0, description="Shortest relevant hop count from seed indicator (0 = seed)")
    attribution_strength: ConfidenceLevel = Field(..., description="Highest confidence path reaching this indicator")
    is_contextual_only: bool = Field(False, description="True if connected only via weak hosting/provider edges")


class RelationshipRecord(BaseModel):
    id: str = Field(..., description="Unique relationship ID, e.g., REL-001")
    source_id: str
    target_id: str
    source_value: str
    target_value: str
    relationship_type: str = Field(..., description="e.g., uses_certificate, hosted_on_ip, references_upi")
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    confidence_level: ConfidenceLevel
    is_weak_context: bool = Field(False, description="True for weak edges (shared IP / hosting provider) that must not trigger uncontrolled pivot expansion")
    evidence: str = Field(..., description="Human-readable evidence explanation backed by synthetic dataset records")
    observed_at: Optional[str] = None


class GraphNode(BaseModel):
    id: str
    type: IndicatorType
    value: str
    label: str
    is_seed: bool = False
    hop_distance: int = 0
    attribution_strength: ConfidenceLevel = ConfidenceLevel.HIGH
    is_contextual_only: bool = False
    first_seen: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    confidence_score: float
    confidence_level: ConfidenceLevel
    is_weak_context: bool = False
    evidence: str
    observed_at: Optional[str] = None


class InvestigationGraph(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]


class ConnectionChain(BaseModel):
    chain_id: str
    summary: str
    confidence_level: ConfidenceLevel
    steps: List[str] = Field(..., description="Ordered human-readable steps explaining how the seed connects to discovered indicators")


class InvestigationStats(BaseModel):
    total_indicators: int
    total_relationships: int
    strong_connections: int
    weak_connections: int
    category_counts: Dict[str, int]


class InvestigateRequest(BaseModel):
    indicator: str = Field(..., min_length=1, description="Suspicious domain, UPI ID, or phone number (treated strictly as untrusted data)")
    indicator_type: Optional[SeedIndicatorType] = Field(None, description="Optional explicit seed type; auto-detected if omitted")
    max_depth: int = Field(4, ge=1, le=8, description="Maximum pivot depth across strong relationships")
    include_weak_context: bool = Field(True, description="Include directly attached weak contextual links without pivoting through them")


class InvestigateResponse(BaseModel):
    investigation_id: str
    investigated_at: str
    elapsed_ms: float
    seed_indicator: IndicatorRecord
    summary_stats: InvestigationStats
    discovered_indicators: List[DiscoveredIndicator]
    relationships: List[RelationshipRecord]
    graph: InvestigationGraph
    connection_chains: List[ConnectionChain]


class EvidenceTableRow(BaseModel):
    indicator_id: str
    indicator_value: str
    indicator_type: IndicatorType
    relationship_summary: str
    supporting_evidence: str
    confidence_level: ConfidenceLevel
    is_weak_context: bool = False


class TimelineEvent(BaseModel):
    date: str
    indicator_id: str
    indicator_value: str
    event_description: str
    source_record_id: str


class RecommendedAction(BaseModel):
    action_id: str
    title: str
    recipient: str
    rationale: str
    supporting_indicators: List[str]
    priority: str = Field(..., description="High | Medium | Low")


class CaseFileOverview(BaseModel):
    case_id: str
    investigation_id: str
    seed_indicator: str
    seed_category: IndicatorType
    generated_at: str
    total_discovered_indicators: int
    total_discovered_relationships: int
    infrastructure_categories: List[str]


class CaseFileLimitations(BaseModel):
    strong_evidence_summary: List[str]
    weak_evidence_summary: List[str]
    unverified_items: List[str]
    cannot_conclude: List[str]


class CaseFileRequest(BaseModel):
    investigation_id: Optional[str] = None
    indicator: Optional[str] = None
    investigation_result: Optional[InvestigateResponse] = Field(
        None,
        description="Optional cached investigation result so report generation does not re-run the Pivot Engine unnecessarily",
    )


class CaseFileResponse(BaseModel):
    overview: CaseFileOverview
    executive_summary: str
    evidence_table: List[EvidenceTableRow]
    relationship_analysis: List[str]
    graph_snapshot: InvestigationGraph
    timeline: List[TimelineEvent]
    recommended_actions: List[RecommendedAction]
    limitations_and_confidence: CaseFileLimitations


class HealthResponse(BaseModel):
    status: str
    dataset_loaded: bool
    total_indicators: int
    total_relationships: int
    supported_seed_types: List[SeedIndicatorType]


class IndicatorSuggestion(BaseModel):
    id: str
    type: IndicatorType
    value: str
    label: str
    first_seen: Optional[str] = None
