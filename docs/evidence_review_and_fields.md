# Dataset Evidence Review & Report Generator Evidence Field Specification

## 1. Cross-Branch Dataset Evidence Sufficiency Review

Before building the automated Case File generator (Part C), we audited the synthetic datasets across all active repository branches (`Lakshya`, `origin/Naman`, and `origin/main`) against the reporting requirements in Sections 5.3 (A–H), 5.4, 5.5, and 10.1–10.6.

### 1.1 Observed Dataset Snapshots

| Branch | Indicators | Relationships | Null `first_seen` | Null `observed_at` | Empty `evidence` | Key Characteristics |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`origin/Naman`** (`8606e77`) | `432` | `571` | `47` | `46` | `0` | Full `>=300` world; 9 indicator types, 8 relationship types, `policy.py` rules |
| **`origin/main`** (`dab4fc1`) | `30` | `38` | `0` | `0` | `0` | Small sample with `impersonated_theme`, `risk_signal`, `is_weak_context` |
| **`Lakshya`** (`c2ebc23`) | `30` | `35` | `1` | `1` | `0` | Small sample with `last_seen`, `confidence_score`, `explanation`, `page_title` |

### 1.2 Is There Enough Evidence for Useful Case Reports?

**Verdict: Yes for core graph pivoting, evidence tables, timelines, and decoy-aware limitations — with 5 specific evidence gaps that the Report Generator (or dataset enrichment) must handle.**

#### What IS Already Sufficient
1. **Traceable Graph Identifiers (`id`)**: Every indicator (`IND-*`) and relationship (`REL-*`) has a unique ID so every claim in Sections C, D, F, G, and H can cite a concrete synthetic record.
2. **All 8 Relationship Types & Decoy Separation**: All branches distinguish strong technical fingerprints (`uses_certificate`, `uses_phishing_kit`, `contains_tracking_id`, `references_upi`, `references_phone`, `references_email`) from weak hosting overlaps (`hosted_on_ip`, `hosted_by_provider` / `uses_hosting_provider`).
3. **Chronological Timeline Data (`first_seen`, `observed_at`)**:
   - `origin/Naman` populates `385/432` indicator `first_seen` timestamps and `525/571` relationship `observed_at` timestamps, while intentionally keeping `47` indicator dates and `46` relationship dates as `null`.
   - `Lakshya` populates `29/30` indicator dates and `34/35` relationship dates, keeping `IND-PHN-003` / `REL-034` as `null`.
   - This gives realistic chronological timelines **and** lets Section F explicitly test `"Date not available in dataset"` without fabricating dates.
4. **Non-Empty Evidence Strings**: Zero records across all three branches have empty `evidence` strings.

#### Gaps Identified for Non-Technical Case Reports
1. **Terse / Formulaic `evidence` Strings in `origin/Naman`**:
   - Example from `origin/Naman`: `"echallan-pay-01.example uses certificate CERT-101"`.
   - While technically traceable, repeating `<source> <relation> <target>` does not explain *how* the artifact was observed (e.g., TLS handshake SHA-256 match, HTML checkout payload, DNS A record) or *why* it matters to a non-technical officer.
   - **Mitigation**: Either enrich `campaign_generator.py` / `decoy_generator.py` with observation-method templates, or have the Report Generator pair `evidence` with a deterministic plain-language `explanation` derived from `relationship_type` + indicator `metadata`.
2. **Missing Numeric `confidence_score` in Raw `origin/Naman` Edges**:
   - `origin/Naman:data/relationships.json` stores qualitative `"confidence"` (`"high"`, `"medium"`, `"low"`, `"very_low"`) without `confidence_score`.
   - **Mitigation**: The Report Generator must receive `confidence_score` from the Pivot Engine (`backend/engine/policy.py` scores: `0.92`, `0.90`, `0.88`, `0.85`, `0.84`, `0.75`, `0.30`, `0.15`) rather than reading raw `relationships.json` directly.
3. **Missing `last_seen` Activity Window in `origin/Naman` & `origin/main`**:
   - Only `Lakshya` includes `last_seen`. Without `last_seen`, Section F (Timeline) can report initial observation dates and relationship `observed_at` dates, which is valid as long as the report does not claim an active end date that is absent from the dataset.
4. **Thin Domain Lure Context in `origin/Naman`**:
   - `origin/Naman` domain metadata contains `brand` and `registrar`, whereas `Lakshya` adds `page_title` / `claimed_brand` and `origin/main` adds `impersonated_theme` / `risk_signal`.
   - **Mitigation**: The Report Generator should use `metadata.claimed_brand` or `metadata.brand` + `metadata.impersonated_theme` / `metadata.page_title` when present, and fall back safely to the domain value + category label when omitted.
5. **Cross-Branch Schema Field Divergence**:
   - `origin/Naman` uses `type`, `source`, `target`, `confidence`; `Lakshya` uses `category`, `source_id`, `target_id`, `confidence_level`, `confidence_score`, `explanation`.
   - **Mitigation**: Define a canonical normalized evidence contract (`backend/reports/evidence_contract.py`) that the Report Generator consumes from the Pivot Engine.

---

## 2. Required Evidence Fields for the Report Generator (Part C)

The Report Generator must consume **only** the Pivot Engine's investigation output (never `evaluation/answer_key.json` and never unindexed full-world scans). Below are the exact evidence fields required across all report modules.

### 2.1 Seed & Investigation Header Fields
| Field | Type | Required | Used In | Fallback / Rule |
| :--- | :--- | :---: | :--- | :--- |
| `investigation_id` | `string` | Yes | Section B, Metadata | Unique run ID (`INV-...`) |
| `investigated_at` | `datetime` | Yes | Section B | UTC ISO-8601 timestamp of investigation |
| `seed_indicator.id` | `string` | Yes | Sections A, B, D, E | Internal ID (`IND-...`) |
| `seed_indicator.value` | `string` | Yes | Sections A, B, D, E | Domain, UPI ID, or phone placeholder |
| `seed_indicator.category` | `enum` | Yes | Sections A, B | `domain`, `upi_id`, or `phone_number` |
| `execution_time_ms` | `float` | Recommended | Operational SLA log | Verifies `< 10000 ms` requirement |

### 2.2 Per-Indicator Evidence Fields (`discovered_indicators[]`)
| Field | Type | Required | Used In | Fallback / Rule |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `string` | Yes | Sections C, F, G, H | Traceable `IND-*` record ID |
| `category` | `enum` | Yes | Sections B, C, D, E, G | Drives legend, plain-language labels, and action routing |
| `value` | `string` | Yes | Sections A, C, D, E, F, G | Displayed indicator string |
| `first_seen` | `string \| null` | Yes | Section F | If `null`, emit `"Date not available in dataset"` |
| `last_seen` | `string \| null` | Optional | Section F | Included only when present in dataset |
| `hop_distance` | `int` | Yes | Sections D, E | `0` for seed, `1..N` for discovered nodes |
| `is_seed` | `bool` | Yes | Sections B, E | Highlights origin node visually |
| `highest_confidence` | `enum` | Yes | Sections C, H | `High`, `Medium`, `Low`, or `Very Low` |
| `connection_role` | `enum` | Yes | Sections C, D, H | `seed`, `strong_pivot`, `corroborating`, or `weak_context` |
| `metadata` | `object` | Yes | Sections A, C, G | Safe fields only: `brand`/`claimed_brand`, `page_title`, `registrar`, `issuer`, `template_family`/`kit_hash`, `vendor`/`analytics_platform`, `psp`/`psp_handle`, `asn`/`subnet` |

### 2.3 Per-Relationship Evidence Fields (`relationships[]`)
| Field | Type | Required | Used In | Fallback / Rule |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `string` | Yes | Sections C, F | Traceable `REL-*` record ID |
| `source_id` / `target_id` | `string` | Yes | Sections D, E | Node IDs |
| `source_value` / `target_value` | `string` | Yes | Sections C, D | Human-readable labels |
| `source_category` / `target_category` | `enum` | Yes | Section D | Needed to phrase chains cleanly |
| `relationship_type` | `enum` | Yes | Sections C, D, E, G | One of the 8 defined types |
| `confidence_level` | `enum` | Yes | Sections A, C, D, E, H | `High`, `Medium`, `Low`, or `Very Low` |
| `confidence_score` | `float` | Yes | Sections C, E | Numeric `0.0–1.0` from dataset or `POLICY` |
| `is_weak_context` | `bool` | Yes | Sections C, D, E, H | Separates weak hosting overlap from strong links |
| `pivot_followed` | `bool` | Yes | Sections D, E, H | Shows whether traversal continued past this edge |
| `evidence` | `string` | Yes | Sections C, D | Traceable technical observation from dataset |
| `plain_language_reason` | `string` | Yes | Sections A, D | Non-technical explanation (from dataset `explanation` or deterministic template) |
| `observed_at` | `string \| null` | Yes | Section F | If `null`, mark `"Date not available in dataset"` |

### 2.4 Pivot Reasoning & Boundary Fields
| Field | Type | Required | Used In | Fallback / Rule |
| :--- | :--- | :---: | :--- | :--- |
| `reasoning_chains[]` | `list` | Yes | Section D | Ordered multi-hop paths from seed to key discovered assets |
| `expansion_boundaries[]` | `list[str]` | Yes | Sections A, D, H | Explains where traversal stopped on `hosted_on_ip` / `hosted_by_provider` |

---

## 3. Section-by-Section Mapping (Sections A–H)

| Report Section | Primary Evidence Inputs | Strict Guardrails |
| :--- | :--- | :--- |
| **A. Executive Summary** | `seed_indicator`, counts of strong vs. weak links, top shared fingerprints (`ssl_certificate`, `phishing_kit`, `tracking_id`, `upi_id`), `metadata.brand`/`claimed_brand`, `expansion_boundaries` | Plain language only; use hedged attribution (`suspicious infrastructure`, `potentially related`, `likely impersonation`). |
| **B. Investigation Overview** | `case_id`, `investigation_id`, `investigated_at`, `seed_indicator`, `summary_stats.categories_breakdown` | Counts must match `EvidenceTable` and `InvestigationGraph` 1:1. |
| **C. Evidence & Indicator Table** | `discovered_indicators[]`, `relationships[]` (`id`, `evidence`, `confidence_level`, `confidence_score`, `is_weak_context`) | Every row cites a `REL-*` or `IND-*` ID and labels strong technical matches vs. weak contextual overlaps. |
| **D. Infrastructure Relationship Analysis** | `reasoning_chains[]`, `relationships[]` (`plain_language_reason`, `pivot_followed`), `expansion_boundaries[]` | Must explain *why* nodes connect and explicitly separate non-pivoted weak hosting edges. |
| **E. Investigation Graph** | `graph.nodes[]`, `graph.edges[]` (`category`, `is_seed`, `confidence_level`, `pivot_followed`) | Visual legend must distinguish indicator types and solid (strong) vs. dashed (weak context) edges; identical graph drives UI and PDF. |
| **F. Timeline** | Indicator `first_seen` (+ optional `last_seen`) and relationship `observed_at` | Sorted chronologically; missing dates must output `"Date not available in dataset"` — never synthesize dates. |
| **G. Recommended Actions** | Presence of `upi_id`, connected `domain`s, `ip_address`/`hosting_provider`, `phishing_kit`, `phone_number`/`email` | Emit actions only when supporting indicators exist (`>=3` when supported; never invent actions to hit a count; never assume guilt). |
| **H. Limitations & Confidence** | Strong vs. weak edge counts, `expansion_boundaries[]`, indicators with `null` dates, weak context edges | Must explicitly state that shared hosting/IPs do not establish common campaign ownership and that the platform does not identify individuals. |
