# Case File Structure & Report Sections Specification

Every generated case file (both JSON and PDF) is derived from a single `InvestigationResponse` so that machine-readable and human-readable outputs stay 100% consistent.

Language rules enforced across all sections:
- Map technical infrastructure only; never name, locate, or profile individuals.
- Every claim must cite an existing record ID (`IND-...` or `REL-...`).
- Use honest attribution language (`suspicious infrastructure`, `potentially related`, `likely associated`, `unverified`, `likely impersonation`).
- Missing dates must be explicitly marked `"Date not available in dataset"`.

---

## Top-Level Structure (`CaseFileReport`)

1. `schema_version`: `"1.0.0"`
2. `synthetic_world_notice`: Mandatory disclaimer noting fictional dataset scope.
3. **Section A — `executive_summary`** (`ExecutiveSummarySection`)
4. **Section B — `investigation_overview`** (`InvestigationOverviewSection`)
5. **Section C — `evidence_table`** (`List[EvidenceTableRow]`)
6. **Section D — `relationship_analysis`** (`RelationshipAnalysisSection`)
7. **Section E — `investigation_graph`** (`InvestigationGraphSection`)
8. **Section F — `timeline`** (`List[TimelineEvent]`)
9. **Section G — `recommended_actions`** (`List[RecommendedActionItem]`)
10. **Section H — `limitations_and_confidence`** (`LimitationsAndConfidenceSection`)

---

## Detailed Section Breakdown

### Section A: Executive Summary
Designed to be understood in under two minutes by a non-technical law-enforcement reader:
- `headline`: Concise summary title.
- `plain_language_summary`: 3–5 sentences explaining what indicator was submitted, what connected infrastructure was found, which technical fingerprints linked them, and overall confidence.
- `seed_description`: Plain-language description of the starting indicator.
- `key_fingerprints_found`: List of shared high-confidence technical artifacts (certificates, phishing kits, tracking IDs, UPI IDs).
- `overall_assessment`: Honest attribution summary (no presumption of guilt).
- `key_limitation_note`: Explicit caveat about weak links (e.g., shared IPs/hosting providers).

### Section B: Investigation Overview
Structured metadata block:
- `case_id` (e.g., `CASE-20261204-0001`)
- `investigation_id` (links to Pivot Engine run)
- `seed_indicator` & `seed_category`
- `investigation_datetime` (ISO-8601 UTC)
- `total_discovered_indicators`
- `total_discovered_relationships`
- `infrastructure_categories`: Count per category (`domain`, `upi_id`, `ssl_certificate`, etc.)

### Section C: Evidence and Indicator Table
Tabular list separating strong technical matches from weak contextual overlaps:
- `indicator_id`, `indicator_value`, `category`
- `relationship_type`
- `evidence_summary` & `supporting_relationship_id`
- `confidence_level` (`High` / `Medium` / `Low` / `Very Low`) & `confidence_score` (`0.0–1.0`)
- `classification`: `"Strong Technical Match"` vs `"Weak Contextual Overlap"`

### Section D: Infrastructure Relationship Analysis
Step-by-step narrative translating graph hops into readable prose:
- `narrative`: Overview paragraph explaining how the pivot chain unfolded.
- `pivot_chains`: Ordered list of steps (`from_indicator` -> `relationship_type` -> `to_indicator`, confidence, plain-language explanation, evidence).
- `weak_contextual_links_summary`: Explicitly explains which shared IPs/providers were observed as context without attributing them to the scam operation.

### Section E: Investigation Graph
Visual representation data:
- `graph`: Full `nodes` and `edges` payload.
- `category_legend`: Color/shape key distinguishing domains, IPs, UPI IDs, phone numbers, certificates, phishing kits, tracking IDs, emails, and hosting providers.
- `visual_caption`: Plain-language guide for reading solid (strong pivot) vs dashed (weak contextual) edges.
- In PDF export: rendered vector/PNG diagram embedded directly in Section E.

### Section F: Timeline
Strict chronological log derived solely from `first_seen` / `observed_at` timestamps in `world.json` and `relationships.json`:
- `event_date`: ISO date string or `null`
- `date_status`: `"recorded"` or `"Date not available in dataset"`
- `indicator_id`, `indicator_value`
- `event_description`
- `supporting_record_id`

### Section G: Recommended Actions
Evidence-driven next steps (at least 3 when supported by findings; never padded with invented actions):
- `action_id`
- `finding_basis`: Specific discovered indicator/relationship pattern.
- `recommended_action`: Concrete investigative/preservation step.
- `suggested_recipient`: e.g., Payment/Bank Nodal Team, Cybercrime Takedown Authority, Hosting Provider Abuse Desk, Digital Forensics Unit.
- `priority`: `High`, `Medium`, or `Contextual`.
- `supporting_indicator_ids`: Traceable IDs from the investigation.

### Section H: Evidence Limitations and Confidence
Explicit transparency block:
- `indicators_discovered_summary`
- `strong_evidence_summary`
- `weak_evidence_summary`
- `unverified_information`: Items that cannot be proven from synthetic records alone (e.g., actual beneficial ownership, real-world bank account holder identity, live takedown status).
- `non_attributable_conclusions`: Explicit statements that shared hosting/IPs do not establish common campaign ownership and that the report does not identify individuals.
