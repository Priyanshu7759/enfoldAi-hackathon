/**
 * TypeScript API contracts matching backend/models/schemas.py.
 */

export type IndicatorType =
  | "domain"
  | "ip_address"
  | "upi_id"
  | "phone_number"
  | "ssl_certificate"
  | "tracking_id"
  | "phishing_kit"
  | "email"
  | "hosting_provider";

export type IndicatorStatus = "active" | "inactive" | "sinkholed" | "observed";

export type RelationshipType =
  | "USES_CERTIFICATE"
  | "USES_PHISHING_KIT"
  | "CONTAINS_TRACKING_ID"
  | "REFERENCES_UPI"
  | "REFERENCES_PHONE"
  | "REFERENCES_EMAIL"
  | "REDIRECTS_TO"
  | "HOSTED_ON_IP"
  | "OPERATED_BY_PROVIDER"
  | "SHARES_COMMON_SERVICE";

export type ConfidenceLevel = "high" | "medium" | "low" | "very_low";

export interface HealthResponse {
  status: "ok" | "degraded";
  dataset_loaded: boolean;
  dataset_type: "sample" | "full" | null;
  total_indicators: number;
  total_relationships: number;
  supported_seed_types: IndicatorType[];
  engine_ready: boolean;
}

export interface IndicatorSearchItem {
  id: string;
  type: IndicatorType;
  value: string;
  status: IndicatorStatus;
  first_seen: string | null;
}

export interface IndicatorSearchResponse {
  query: string;
  total_matches: number;
  results: IndicatorSearchItem[];
}

export interface PivotRequest {
  seed_value: string;
  seed_type?: IndicatorType | null;
  max_depth?: number;
  include_weak_context?: boolean;
}

export interface RelationshipEvidence {
  summary: string;
  observation_source: string;
  artifact_ref: string;
  matching_attribute?: string | null;
}

export interface DiscoveredIndicator {
  id: string;
  type: IndicatorType;
  value: string;
  status: IndicatorStatus;
  first_seen: string | null;
  last_seen: string | null;
  metadata: Record<string, unknown>;
  tags: string[];
  hop_distance: number;
  is_seed: boolean;
  highest_confidence_level: ConfidenceLevel;
  highest_confidence_score: number;
  connection_role: "seed" | "strong_pivot" | "corroborating" | "weak_context";
}

export interface DiscoveredRelationship {
  id: string;
  source_id: string;
  target_id: string;
  source_value: string;
  target_value: string;
  relationship_type: RelationshipType;
  confidence_level: ConfidenceLevel;
  confidence_score: number;
  pivot_traversed: boolean;
  is_weak_context: boolean;
  observed_at: string | null;
  explanation: string;
  evidence: RelationshipEvidence;
}

export interface ReasoningStep {
  from_indicator_id: string;
  from_value: string;
  relationship_type: RelationshipType;
  to_indicator_id: string;
  to_value: string;
  confidence_level: ConfidenceLevel;
  reason: string;
}

export interface ReasoningChain {
  target_indicator_id: string;
  target_value: string;
  target_type: IndicatorType;
  hop_count: number;
  path_confidence: ConfidenceLevel;
  steps: ReasoningStep[];
}

export interface GraphNodeDTO {
  id: string;
  type: IndicatorType;
  label: string;
  is_seed: boolean;
  hop_distance: number;
  confidence_level: ConfidenceLevel;
  connection_role: string;
  metadata: Record<string, unknown>;
}

export interface GraphEdgeDTO {
  id: string;
  source: string;
  target: string;
  relationship_type: RelationshipType;
  label: string;
  confidence_level: ConfidenceLevel;
  confidence_score: number;
  is_weak_context: boolean;
  pivot_traversed: boolean;
}

export interface InvestigationGraphDTO {
  nodes: GraphNodeDTO[];
  edges: GraphEdgeDTO[];
}

export interface InvestigationSummaryStats {
  total_discovered_indicators: number;
  total_discovered_relationships: number;
  indicators_by_type: Record<string, number>;
  relationships_by_confidence: Record<string, number>;
  weak_context_nodes_count: number;
  suppressed_weak_expansions_count: number;
}

export interface PivotInvestigationResponse {
  investigation_id: string;
  created_at: string;
  execution_time_ms: number;
  seed_indicator: DiscoveredIndicator;
  summary_stats: InvestigationSummaryStats;
  indicators: DiscoveredIndicator[];
  relationships: DiscoveredRelationship[];
  reasoning_chains: ReasoningChain[];
  graph: InvestigationGraphDTO;
  contextual_warnings: string[];
}

export interface GenerateReportRequest {
  investigation_id?: string | null;
  seed_value?: string | null;
  seed_type?: IndicatorType | null;
  investigator_note?: string | null;
}

export interface CaseFileReport {
  schema_version: string;
  overview: {
    case_id: string;
    investigation_id: string;
    generated_at: string;
    seed_indicator_value: string;
    seed_indicator_type: IndicatorType;
    total_discovered_indicators: number;
    total_discovered_relationships: number;
    discovered_categories: IndicatorType[];
    overall_assessment_confidence: ConfidenceLevel;
  };
  executive_summary: string;
  evidence_table: Array<{
    indicator_id: string;
    indicator_value: string;
    indicator_type: IndicatorType;
    relationship_summary: string;
    confidence_level: ConfidenceLevel;
    confidence_score: number;
    evidence_strength_group: "strong_technical" | "corroborating" | "weak_contextual";
    artifact_ref: string;
  }>;
  relationship_analysis: Array<{
    chain_title: string;
    narrative: string;
    confidence_level: ConfidenceLevel;
    hop_count: number;
  }>;
  investigation_graph: InvestigationGraphDTO;
  timeline: Array<{
    event_date: string | null;
    date_label: string;
    indicator_id: string;
    indicator_value: string;
    indicator_type: IndicatorType;
    event_description: string;
    source_record_id: string;
  }>;
  recommended_actions: Array<{
    action_id: string;
    priority: "high" | "medium" | "low";
    target_recipient: string;
    action_title: string;
    rationale: string;
    supporting_indicator_ids: string[];
  }>;
  confidence_and_limitations: {
    strong_evidence_summary: string[];
    weak_contextual_summary: string[];
    unverified_or_missing_data: string[];
    analytical_limitations: string[];
  };
  export_links: Record<string, string>;
}
