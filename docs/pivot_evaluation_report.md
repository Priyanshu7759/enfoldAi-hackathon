# Pivot Engine Evaluation Report (Tested Against `origin/Naman` @ `a4f638a`)

## 1. Scope & Test Execution

Evaluated the Part A Pivot Engine (`backend/engine/graph_builder.py`, `confidence_engine.py`, `pivot_engine.py`, `policy.py`) against the 432-indicator / 571-relationship synthetic dataset (`data/world.json`, `data/relationships.json`) and isolated ground truth (`evaluation/answer_key.json`) from `origin/Naman` (`a4f638a`).

### Baseline Unit Tests & Performance
- **`pytest tests/test_graph_engine.py`**: `8/8` tests **PASSED** in `0.78s`.
- **Full Campaign Seed Sweep**: Executed BFS (`max_depth=4`) across all **`84`** seedable campaign indicators (`domain`, `upi`, `phone` across Campaigns A, B, and C).
- **Execution Time**: Maximum observed query time was **`2.51 ms`**, well inside the `< 10,000 ms` (`10s`) performance requirement.
- **Weak Hosting Decoys (Decoy 1 & Decoy 3)**: `hosted_on_ip` (`0.30 < 0.70`) and `hosted_by_provider` (`0.15 < 0.70`) were properly blocked from expanding into unrelated co-hosted legitimate domains (e.g., `citybookshop.example`, `greenvalleyclinic.example`).

---

## 2. False Connections Identified

Cross-checking Pivot Engine outputs against `evaluation/answer_key.json` revealed **two critical false-connection leaks**:

### False Connection 1: Generic Tracking ID (`TRACK-900` — Decoy 4) Leaks 70 Legitimate Nodes
- **Root Cause**: `contains_tracking_id` has a flat threshold (`0.80`) and score (`0.88`, `high`) with **no fan-out / degree guard** and no check for shared third-party analytics tags.
- **Observed Impact**:
  - `TRACK-900` (`vendor: ExampleMetrics`) is linked to **32 legitimate sites** (`lotuspharmacy-31.example` through `freshfarmproduce-62.example`), plus `traffic-notice-11.example` (Campaign A) and `delivery-fee-11.example` (Campaign C) — degree `34`.
  - **`21 / 84` (`25.0%`)** of campaign seed investigations leak legitimate nodes into `discovered_entities`.
  - Starting from `traffic-notice-11.example` discovers `100` entities: **`70` legitimate nodes**, `11` Campaign C nodes, and `1` Campaign B node.
  - Starting from `delivery-fee-11.example` discovers `101` entities: **`70` legitimate nodes** and `6` Campaign A nodes.
- **Required Fix**: Flag high-degree/shared tracking identifiers (or downgrade `contains_tracking_id` when degree exceeds a threshold / spans unrelated domain clusters) as contextual-only (`pivot_followed=False`) rather than traversing into 32 legitimate websites.

### False Connection 2: Shared Phishing Kit (`KIT-ECHALLAN` — Decoy 2) Merges Separate Campaigns
- **Root Cause**: `bank-kyc-update-05.example` (Campaign B) shares `KIT-ECHALLAN` with Campaign A via `uses_phishing_kit` (`confidence: high`, score `0.85 >= 0.80`).
- **Observed Impact**:
  - **`43 / 84` (`51.2%`)** of campaign seed investigations traverse across `KIT-ECHALLAN` and pull nodes from a different scam campaign into the same result set.
  - Example: `echallan-pay-01.example` (Campaign A) pulls `10` Campaign B nodes; `bank-kyc-update-05.example` (Campaign B) pulls `22` Campaign A nodes (`51` total entities).
- **Required Fix**: Per Section 3.4 (Decoy 2), reusing a phishing kit establishes a technical similarity, not automatic proof of same-operation ownership. Either assign `medium` / conditional pivot weight to shared off-the-shelf kits or cap expansion / emit an explicit cross-campaign caveat warning in `warnings` and `Section H`.

---

## 3. Case File Evidence Sufficiency Assessment

Checking `InvestigationResult.to_dict()` from `pivot_engine.py` against `docs/evidence_review_and_fields.md` (Sections A–H):

### Sufficient Today
- Unique `IND-*` and `REL-*` IDs for traceability (`discovered_entities`, `discovered_relationships`).
- Ordered `investigation_path` steps (`PathStep[]`) for building Section D relationship chains.
- `first_seen` on entities and `observed_at` on `QualifyingRelationship` (with `null` values preserved for Section F `"Date not available in dataset"`).

### Gaps Blocking Complete Case File Generation
1. **Rejected Weak Context Edges Exclude Target Nodes (`discovered_entities`)**:
   - When `hosted_on_ip` or `hosted_by_provider` fails its threshold, `pivot_engine.py` records it in `rejected_relationships` but does **not** include the 1-hop contextual IP/provider node in `discovered_entities` (and `RejectedRelationship` omits `observed_at`, `source_type`, and `target_type`).
   - *Impact*: Section C (Evidence Table), Section E (Investigation Graph), and Section F (Timeline) miss the 1-hop contextual hosting infrastructure unless the adapter reconstructs nodes from `rejected_relationships` + `world.json`.
2. **Missing Endpoint Categories & Confidence Metadata**:
   - `QualifyingRelationship`, `RejectedRelationship`, and `PathStep` lack `source_type` / `target_type`.
   - `DiscoveredEntity` lacks `highest_confidence` and `connection_role` (`seed` | `strong_pivot` | `corroborating` | `weak_context`), which Section C needs to group strong matches vs. weak context.
3. **Missing Run Header Fields on `InvestigationResult`**:
   - Missing `investigation_id`, `created_at`, and `execution_time_ms` needed for Section B (Investigation Overview).

---

## 4. Missing Explanations Identified

1. **Empty `warnings` List (`warnings: []`)**:
   - Even when `echallan-pay-01.example` rejects `14` weak edges (`hosted_on_ip`, `hosted_by_provider`) or when `traffic-notice-11.example` traverses a degree-34 tracking tag (`TRACK-900`), `InvestigationResult.warnings` is empty `[]`.
   - *Required*: Populate plain-language boundary warnings explaining why weak hosting edges were stopped and flagging high-fan-out or cross-theme artifacts.
2. **Threshold-Only `rejection_reason` on `RejectedRelationship`**:
   - Current text: `"Confidence 0.30 (low) is below minimum threshold 0.70 for relationship type 'hosted_on_ip'."`
   - *Missing*: Non-technical investigative explanation required by Section 4.5 / 5.3.H (e.g., *"Shared hosting IP 192.0.2.11 is included as contextual infrastructure only; co-hosted sites do not imply common ownership."*).
3. **Formulaic `evidence` Strings Without `plain_language_reason`**:
   - Current `evidence` strings only restate the graph edge (`"echallan-pay-01.example uses certificate CERT-101"`). There is no separate plain-language explanation of *what the match means* or *how it was observed* for non-technical investigators.
4. **No Node-Level `inclusion_reason` on `DiscoveredEntity`**:
   - Selecting a node in the UI graph or rendering Section C requires a concise human-readable summary of why that indicator entered the investigation.
