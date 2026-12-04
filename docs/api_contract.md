# API Request & Response Contract

Base URL (local dev): `http://localhost:8000` (Frontend proxies `/api/*` via Vite).

> **Security & Safety Rules:**
> - All user-supplied indicator inputs are treated strictly as untrusted data strings (never executed or interpreted as instructions).
> - `evaluation/answer_key.json` is never accessed or exposed by any API endpoint.
> - All evidence, timeline dates, and recommendations must reference actual records from `data/world.json` and `data/relationships.json`.

---

## 1. Health & Dataset Status

### `GET /api/health`

**Response `200 OK`**
```json
{
  "status": "ok",
  "dataset_loaded": true,
  "total_indicators": 30,
  "total_relationships": 38,
  "supported_seed_types": ["domain", "upi_id", "phone"]
}
```

---

## 2. Indicator Suggestions / Lookup

### `GET /api/indicators/suggestions?q=&type=domain|upi_id|phone`

Returns searchable sample/indexed seed indicators (`domain`, `upi_id`, `phone`) for dashboard quick-select and autocomplete.

**Response `200 OK`**
```json
[
  {
    "id": "IND-001",
    "type": "domain",
    "value": "echallan-pay.example",
    "label": "Fake E-Challan Portal",
    "first_seen": "2026-11-20"
  }
]
```

---

## 3. Run Pivot Investigation (Part A)

### `POST /api/investigate`

**Request Body**
```json
{
  "indicator": "echallan-pay.example",
  "indicator_type": "domain",
  "max_depth": 4,
  "include_weak_context": true
}
```
- `indicator_type` is optional (`null` enables backend auto-detection among `domain`, `upi_id`, `phone`).
- `include_weak_context`: when `true`, directly attached weak relationships (`shared_hosting_ip`, `shared_hosting_provider`) are included as contextual nodes with `is_weak_context: true`, but the Pivot Engine **does not** traverse past them.

**Response `200 OK`**
```json
{
  "investigation_id": "INV-20261204-001",
  "investigated_at": "2026-12-04T12:55:00Z",
  "elapsed_ms": 18.4,
  "seed_indicator": {
    "id": "IND-001",
    "type": "domain",
    "value": "echallan-pay.example",
    "label": "echallan-pay.example",
    "first_seen": "2026-11-20",
    "metadata": { "category_hint": "traffic_challan_lure" }
  },
  "summary_stats": {
    "total_indicators": 12,
    "total_relationships": 15,
    "strong_connections": 13,
    "weak_connections": 2,
    "category_counts": {
      "domain": 3,
      "ssl_cert": 1,
      "phishing_kit": 1,
      "upi_id": 2,
      "phone": 2,
      "tracking_id": 1,
      "ip_address": 1,
      "hosting_provider": 1
    }
  },
  "discovered_indicators": [
    {
      "id": "IND-001",
      "type": "domain",
      "value": "echallan-pay.example",
      "label": "echallan-pay.example",
      "first_seen": "2026-11-20",
      "metadata": {},
      "hop_distance": 0,
      "attribution_strength": "High",
      "is_contextual_only": false
    }
  ],
  "relationships": [
    {
      "id": "REL-001",
      "source_id": "IND-001",
      "target_id": "IND-010",
      "source_value": "echallan-pay.example",
      "target_value": "CERT-101",
      "relationship_type": "uses_certificate",
      "confidence_score": 0.94,
      "confidence_level": "High",
      "is_weak_context": false,
      "evidence": "TLS certificate fingerprint CERT-101 observed on echallan-pay.example.",
      "observed_at": "2026-11-20"
    }
  ],
  "graph": {
    "nodes": [],
    "edges": []
  },
  "connection_chains": [
    {
      "chain_id": "CHAIN-01",
      "summary": "echallan-pay.example connects to traffic-fine-verify.example via shared certificate CERT-101",
      "confidence_level": "High",
      "steps": [
        "echallan-pay.example uses certificate CERT-101 (High)",
        "CERT-101 is also used by traffic-fine-verify.example (High)"
      ]
    }
  ]
}
```

**Error Responses**
- `404 Not Found`: `{ "detail": "Indicator not found in synthetic dataset." }`
- `400 Bad Request`: `{ "detail": "Unsupported seed indicator type. Supported types: domain, upi_id, phone." }`

---

## 4. Generate Automated Case File (Part C)

### `POST /api/case-file`

Accepts either a cached `investigation_result` (preferred so the Pivot Engine does not re-run) or an `indicator` / `investigation_id`.

**Request Body**
```json
{
  "investigation_id": "INV-20261204-001",
  "indicator": "echallan-pay.example",
  "investigation_result": null
}
```

**Response `200 OK`**
```json
{
  "overview": {
    "case_id": "CASE-20261204-001",
    "investigation_id": "INV-20261204-001",
    "seed_indicator": "echallan-pay.example",
    "seed_category": "domain",
    "generated_at": "2026-12-04T12:56:00Z",
    "total_discovered_indicators": 12,
    "total_discovered_relationships": 15,
    "infrastructure_categories": ["domain", "ssl_cert", "phishing_kit", "upi_id", "phone"]
  },
  "executive_summary": "Plain-language summary of discovered infrastructure and evidence strength.",
  "evidence_table": [
    {
      "indicator_id": "IND-010",
      "indicator_value": "CERT-101",
      "indicator_type": "ssl_cert",
      "relationship_summary": "Uses certificate CERT-101",
      "supporting_evidence": "Exact SSL/TLS fingerprint match across 2 suspicious domains.",
      "confidence_level": "High",
      "is_weak_context": false
    }
  ],
  "relationship_analysis": [
    "echallan-pay.example presents SSL certificate CERT-101, which is also presented by traffic-fine-verify.example."
  ],
  "graph_snapshot": {
    "nodes": [],
    "edges": []
  },
  "timeline": [
    {
      "date": "2026-11-20",
      "indicator_id": "IND-001",
      "indicator_value": "echallan-pay.example",
      "event_description": "Domain echallan-pay.example first recorded in dataset.",
      "source_record_id": "IND-001"
    }
  ],
  "recommended_actions": [
    {
      "action_id": "ACT-01",
      "title": "Refer suspicious UPI identifiers for payment review",
      "recipient": "Relevant Bank / NPCI Payment Fraud Desk",
      "rationale": "Multiple suspicious payment pages reference synthetic UPI IDs.",
      "supporting_indicators": ["challan.pay@upi.example"],
      "priority": "High"
    }
  ],
  "limitations_and_confidence": {
    "strong_evidence_summary": ["Exact certificate, phishing kit, and tracking ID matches."],
    "weak_evidence_summary": ["Shared hosting IP 192.0.2.10 with city-transport-info.example is contextual only."],
    "unverified_items": ["True ownership of hosting infrastructure cannot be verified from synthetic records."],
    "cannot_conclude": ["Cannot identify individuals behind the infrastructure or prove single ownership across weak links."]
  }
}
```

---

## 5. Case File Exports

### `POST /api/case-file/export/json`
- Request Body: `CaseFileResponse` (or `CaseFileRequest`)
- Response `200 OK`: `application/json` download (`Content-Disposition: attachment; filename="CASE-....json"`).

### `POST /api/case-file/export/pdf`
- Request Body: `CaseFileResponse` (or `CaseFileRequest`)
- Response `200 OK`: `application/pdf` download (`Content-Disposition: attachment; filename="CASE-....pdf"`).
