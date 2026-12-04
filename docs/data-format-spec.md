# Synthetic Data Format, Indicator Types, Relationship Types & Campaign Structure

This specification defines the canonical data contracts for the **Scam Intelligence & Investigation Platform** so all generator, pivot-engine, reporting, and frontend modules work against one consistent schema.

---

## 1. File Separation & Isolation

| File | Location | Access Rules | Purpose |
| :--- | :--- | :--- | :--- |
| **Indicators Dataset** | `data/world.json` | Read by Backend Engine (`graph_builder.py`) | All synthetic indicators (scam + legitimate/contextual). **Must never contain campaign labels or decoy flags.** |
| **Relationships Dataset** | `data/relationships.json` | Read by Backend Engine (`graph_builder.py`) | Directed, typed relationships with confidence levels, scores, and traceable evidence records. |
| **Ground-Truth Answer Key** | `evaluation/answer_key.json` | **Evaluation scripts only.** Strictly forbidden in `backend/engine/` and `backend/reports/`. | Maps indicators to planted campaigns, roles, and decoy classifications for accuracy benchmarking. |

---

## 2. Indicator Types (`world.json`)

The platform supports the 8 core indicator categories from the project specification plus 1 contextual infrastructure category (`hosting_provider`) for modeling shared-provider decoys:

| Enum Value | Description | Format / Safety Rule | Example Value | Seedable? |
| :--- | :--- | :--- | :--- | :--- |
| `domain` | Website address | Must end with `.example` (lowercase) | `echallan-pay.example` | **Yes** (Required) |
| `ip_address` | Hosting IPv4 address | RFC 5737 documentation ranges only (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) | `192.0.2.10` | Contextual / Pivot Target |
| `upi_id` | Synthetic payment identifier | Must use a `.example` domain handle (`<handle>@<psp>.example`) | `trafficfine@upi.example` | **Yes** (Required) |
| `phone_number` | Fictional contact phone | Nonfunctional `+91-000000XXXX` placeholder | `+91-0000000101` | **Yes** (Required) |
| `ssl_certificate` | Certificate fingerprint / ID | Synthetic identifier `CERT-<NNN>` (+ synthetic SHA-256 metadata) | `CERT-101` | Pivot Node |
| `tracking_id` | Analytics / tracking tag ID | Synthetic identifier `TRACK-<NNN>` or `TRACK-<LABEL>` | `TRACK-501` | Pivot Node |
| `phishing_kit` | Reusable phishing kit / template ID | Synthetic identifier `KIT-<NAME>` | `KIT-ALPHA` | Pivot Node |
| `email` | Fictional contact email | Must end with `.example` | `help@echallan-pay.example` | Contextual / Pivot Node |
| `hosting_provider` | Autonomous System / hosting provider | Fictional AS/provider ID (`AS64512-...-EXAMPLE`) | `AS64512-BHARATCLOUD-EXAMPLE` | Contextual Decoy Node |

### `world.json` Top-Level Format

```json
{
  "schema_version": "1.0.0",
  "dataset_type": "sample | full",
  "generated_at": "2026-12-04T12:00:00Z",
  "random_seed": 42,
  "safety_policy": "synthetic_only_rfc5737_rfc2606",
  "indicator_count": 31,
  "indicators": [
    {
      "id": "IND-DOM-001",
      "type": "domain",
      "value": "echallan-pay.example",
      "first_seen": "2026-11-18T09:15:00Z",
      "last_seen": "2026-11-29T18:40:00Z",
      "status": "active",
      "metadata": {
        "page_title": "Parivahan E-Challan Online Fine Payment",
        "claimed_entity": "Traffic Challan Desk (Fictional)",
        "has_payment_form": true,
        "registrar_example": "ExampleReg-IN"
      },
      "tags": ["traffic-fine-lure", "payment-portal"]
    }
  ]
}
```

### Field Definitions (Indicator)
- `id` (`string`, unique): Stable identifier formatted `IND-<TYPE_CODE>-<NNN>`.
- `type` (`IndicatorType`): One of the 9 enum values above.
- `value` (`string`, unique per type): Normalized indicator string.
- `first_seen` (`ISO-8601 datetime | null`): Earliest observed timestamp in the synthetic world (used strictly for factual timelines).
- `last_seen` (`ISO-8601 datetime | null`): Latest observed timestamp.
- `status` (`"active" | "inactive" | "sinkholed" | "observed"`): Neutral operational state (never leaks `"scam"` or `"legitimate"`).
- `metadata` (`object`): Category-specific technical attributes (e.g., `issuer`, `sha256_synthetic` for `ssl_certificate`; `asn`, `provider_name` for `ip_address`; `psp_name` for `upi_id`; `kit_family`, `template_hash` for `phishing_kit`).
- `tags` (`list[string]`): Neutral technical descriptors (no ground-truth campaign names).

---

## 3. Relationship Types & Confidence Model (`relationships.json`)

Every edge in `relationships.json` is explicit, directed, confidence-scored, and evidence-backed.

### Supported Relationship Types & Default Calibration

| `relationship_type` | Allowed Source → Target | Default `confidence_level` | Default `confidence_score` | `pivot_eligible` | Traversal Behavior |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `USES_CERTIFICATE` | `domain` → `ssl_certificate` | `high` | `0.90` | `true` | Full multi-hop pivot (excluding generic CA decoys) |
| `USES_PHISHING_KIT` | `domain` → `phishing_kit` | `high` | `0.85` | `true` | Pivots with cross-campaign caution note when kit is widely reused |
| `CONTAINS_TRACKING_ID` | `domain` → `tracking_id` | `high` | `0.88` | `true` | Full multi-hop pivot (unless `is_common_service` / `very_low`) |
| `REFERENCES_UPI` | `domain` → `upi_id` | `high` | `0.92` | `true` | Full multi-hop pivot (strong attribution signal) |
| `REFERENCES_PHONE` | `domain` → `phone_number` | `high` | `0.84` | `true` | Full multi-hop pivot |
| `REFERENCES_EMAIL` | `domain` → `email` | `medium` | `0.75` | `true` | Pivots when depth allows |
| `REDIRECTS_TO` | `domain` → `domain` | `high` | `0.86` | `true` | Full multi-hop pivot |
| `HOSTED_ON_IP` | `domain` → `ip_address` | `low` | `0.30` | **`false`** | **1-hop contextual attachment only.** Never pivots *outward* from IP to unrelated domains! |
| `OPERATED_BY_PROVIDER` | `ip_address \| domain` → `hosting_provider` | `very_low` | `0.15` | **`false`** | **1-hop contextual attachment only.** Never pivots outward to other provider customers. |
| `SHARES_COMMON_SERVICE` | `domain` → `tracking_id \| ssl_certificate` | `very_low` | `0.15` | **`false`** | **1-hop contextual attachment only.** Models generic CDN/analytics/CA overlaps. |

### `relationships.json` Top-Level Format

```json
{
  "schema_version": "1.0.0",
  "generated_at": "2026-12-04T12:00:00Z",
  "relationship_count": 36,
  "relationships": [
    {
      "id": "REL-001",
      "source_id": "IND-DOM-001",
      "target_id": "IND-CERT-001",
      "relationship_type": "USES_CERTIFICATE",
      "confidence_level": "high",
      "confidence_score": 0.90,
      "pivot_eligible": true,
      "observed_at": "2026-11-18T09:20:00Z",
      "evidence": {
        "summary": "Domain echallan-pay.example serves TLS certificate fingerprint CERT-101.",
        "observation_source": "synthetic_tls_handshake_log",
        "artifact_ref": "tls/echallan-pay.example/cert-101.json",
        "matching_attribute": "fingerprint_id=CERT-101"
      }
    }
  ]
}
```

### Confidence Levels
- `high` (`0.80 – 1.00`): Strong technical/payment fingerprint (shared UPI ID, phone, exact certificate fingerprint, unique tracking ID, or dedicated phishing kit).
- `medium` (`0.55 – 0.79`): Corroborating operational link (shared contact email, secondary kit variant).
- `low` (`0.25 – 0.54`): Weak infrastructure overlap (shared hosting IP address — contextual only).
- `very_low` (`0.00 – 0.24`): Generic infrastructure overlap (shared hosting provider, common third-party analytics/CDN, shared generic CA — contextual only, never used for attribution).

---

## 4. Campaign & Decoy Structure (`evaluation/answer_key.json`)

The synthetic environment models **hidden scam campaigns** alongside **legitimate/decoy infrastructure**:

### Planted Scam Campaigns (Minimum 3 Required)
1. **Fake E-Challan Scam (`CAMP-ECHALLAN-01`, `fake_echallan`)**:
   - Lure: Fake traffic fine payment portals impersonating traffic police / e-challan portals.
   - Core indicators: domains, UPI IDs, phone numbers, emails, SSL certs, tracking IDs, phishing kit, hosting IPs.
2. **Fake Bank KYC Scam (`CAMP-KYC-02`, `fake_bank_kyc`)**:
   - Lure: Urgent KYC verification / account suspension portals.
   - Core indicators: domains, UPI IDs, phone numbers, emails, SSL certs, tracking IDs, phishing kit (partially overlapping a decoy kit), hosting IPs.
3. **Fake Courier Scam (`CAMP-COURIER-03`, `fake_courier`)**:
   - Lure: Parcel redelivery / address-confirmation fee portals.
   - Core indicators: domains, UPI IDs, phone numbers, emails, SSL certs, tracking IDs, phishing kit, hosting IPs.
*(Full 300+ indicator generator can optionally add `CAMP-JOB-04` (`task_job_scam`) and `CAMP-LOAN-05` (`fake_loan_app`).)*

### Required Decoy Patterns (Minimum 3 Types)
1. **Decoy 1 – Shared Hosting (`shared_hosting`)**:
   - Legitimate domains (e.g., `citywater-bill.example`, `local-library-portal.example`) share IP `192.0.2.10` with scam domain `echallan-pay.example`.
   - Expected Pivot Engine behavior: Displays `192.0.2.10` as `low` confidence hosting context, **does not** traverse outward from `192.0.2.10` to pull legitimate websites into the scam network.
2. **Decoy 2 – Shared Phishing Kit (`shared_phishing_kit`)**:
   - Two distinct scam campaigns (`CAMP-ECHALLAN-01` and `CAMP-KYC-02`) both deploy `KIT-ALPHA`.
   - Expected Pivot Engine behavior: Reports the `USES_PHISHING_KIT` technical link, while the Case File explicitly notes that reusing an off-the-shelf kit establishes a technical similarity rather than conclusive proof of single-operator ownership without corroborating payment/cert/tracking links.
3. **Decoy 3 – Shared Infrastructure Provider & Common Service (`shared_infrastructure_provider`, `common_tracking_service`)**:
   - Multiple unrelated scam and legitimate IPs/domains use `AS64512-BHARATCLOUD-EXAMPLE` (`OPERATED_BY_PROVIDER`, `very_low`) or a common analytics snippet `TRACK-COMMON-CDN` (`SHARES_COMMON_SERVICE`, `very_low`).
   - Expected Pivot Engine behavior: Marks `very_low` contextual confidence and blocks expansion.

### `evaluation/answer_key.json` Format

```json
{
  "schema_version": "1.0.0",
  "generated_at": "2026-12-04T12:00:00Z",
  "warning": "GROUND TRUTH EVALUATION ONLY. Operational investigation modules must never read this file.",
  "campaigns": [
    {
      "campaign_id": "CAMP-ECHALLAN-01",
      "name": "Fake E-Challan Fine Portal Network",
      "scam_category": "fake_echallan",
      "description": "Coordinated fake traffic-challan payment portals collecting synthetic UPI payments.",
      "indicator_ids": ["IND-DOM-001", "IND-DOM-002", "..."]
    }
  ],
  "indicator_truth": {
    "IND-DOM-001": {
      "value": "echallan-pay.example",
      "classification": "scam_campaign",
      "campaign_id": "CAMP-ECHALLAN-01",
      "decoy_type": "none",
      "notes": "Primary seed domain for Fake E-Challan campaign"
    },
    "IND-DOM-090": {
      "value": "citywater-bill.example",
      "classification": "legitimate_decoy",
      "campaign_id": null,
      "decoy_type": "shared_hosting",
      "notes": "Legitimate municipal portal co-hosted on 192.0.2.10 as Decoy 1"
    }
  }
}
```
