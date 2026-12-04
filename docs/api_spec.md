# API Request & Response Specification

All endpoints operate strictly on the local synthetic dataset (`data/world.json` and `data/relationships.json`). The operational backend never accesses `evaluation/answer_key.json`.

Base URL: `/api`

---

## 1. `GET /api/health`

Verifies backend readiness and reports indexed graph statistics.

**Response (`200 OK`)**
```json
{
  "status": "ok",
  "dataset_loaded": true,
  "total_indicators": 32,
  "total_relationships": 41,
  "supported_seed_categories": ["domain", "upi_id", "phone_number"]
}
```

---

## 2. `GET /api/indicators/search`

Autocomplete and lookup for indicators in the synthetic dataset.

**Query Parameters**
- `q` (string, required): Substring to match against indicator `value` or `id`.
- `category` (string, optional): Filter by `domain`, `upi_id`, or `phone_number`.
- `limit` (int, optional, default `10`, max `50`).

**Response (`200 OK`)**
```json
{
  "query": "echallan",
  "total_matches": 2,
  "results": [
    {
      "id": "IND-DOM-001",
      "category": "domain",
      "value": "echallan-pay.example",
      "first_seen": "2026-11-20"
    },
    {
      "id": "IND-DOM-002",
      "category": "domain",
      "value": "parivahan-fine-pay.example",
      "first_seen": "2026-11-22"
    }
  ]
}
```

---

## 3. `GET /api/indicators/{indicator_id}`

Returns metadata and direct 1-hop relationships for a single indicator (used when clicking a node in the frontend graph).

**Response (`200 OK`)**
```json
{
  "indicator": {
    "id": "IND-DOM-001",
    "category": "domain",
    "value": "echallan-pay.example",
    "first_seen": "2026-11-20",
    "last_seen": "2026-11-29",
    "metadata": {
      "claimed_brand": "State Traffic E-Challan Portal (Fictional)",
      "page_title": "Online Traffic Challan Settlement",
      "status": "active_synthetic"
    }
  },
  "direct_relationships": [
    {
      "id": "REL-001",
      "source_id": "IND-DOM-001",
      "target_id": "IND-CERT-101",
      "source_value": "echallan-pay.example",
      "target_value": "CERT-101",
      "source_category": "domain",
      "target_category": "ssl_certificate",
      "relationship_type": "uses_certificate",
      "confidence_score": 0.94,
      "confidence_level": "High",
      "evidence": "TLS handshake record shows SHA-256 fingerprint CERT-101.",
      "explanation": "echallan-pay.example presents SSL/TLS certificate CERT-101.",
      "pivot_followed": true,
      "observed_at": "2026-11-20"
    }
  ]
}
```

---

## 4. `POST /api/investigate`

Runs the Pivot Engine from a single seed indicator (`domain`, `upi_id`, or `phone_number`).

**Request Body**
```json
{
  "indicator_value": "echallan-pay.example",
  "indicator_category": "domain",
  "max_depth": 4,
  "include_weak_context": true
}
```

**Response (`200 OK`)**
```json
{
  "investigation_id": "INV-20261204-0001",
  "investigated_at": "2026-12-04T12:50:00Z",
  "seed_indicator": {
    "id": "IND-DOM-001",
    "category": "domain",
    "value": "echallan-pay.example",
    "first_seen": "2026-11-20",
    "last_seen": "2026-11-29",
    "metadata": { "claimed_brand": "State Traffic E-Challan Portal (Fictional)" },
    "hop_distance": 0,
    "is_seed": true,
    "max_path_confidence": "High",
    "attribution_note": "Original seed indicator submitted for investigation."
  },
  "discovered_indicators": [
    {
      "id": "IND-CERT-101",
      "category": "ssl_certificate",
      "value": "CERT-101",
      "first_seen": "2026-11-18",
      "metadata": { "issuer": "Synthetic Let's Encrypt Authority" },
      "hop_distance": 1,
      "is_seed": false,
      "max_path_confidence": "High",
      "attribution_note": "Strong technical correlation via exact certificate fingerprint."
    }
  ],
  "relationships": [
    {
      "id": "REL-001",
      "source_id": "IND-DOM-001",
      "target_id": "IND-CERT-101",
      "source_value": "echallan-pay.example",
      "target_value": "CERT-101",
      "source_category": "domain",
      "target_category": "ssl_certificate",
      "relationship_type": "uses_certificate",
      "confidence_score": 0.94,
      "confidence_level": "High",
      "evidence": "TLS handshake record shows SHA-256 fingerprint CERT-101.",
      "explanation": "echallan-pay.example presents SSL/TLS certificate CERT-101.",
      "pivot_followed": true,
      "observed_at": "2026-11-20"
    }
  ],
  "graph": {
    "nodes": [
      {
        "id": "IND-DOM-001",
        "label": "echallan-pay.example",
        "category": "domain",
        "is_seed": true,
        "hop_distance": 0,
        "confidence_level": "High",
        "metadata": {}
      }
    ],
    "edges": [
      {
        "id": "REL-001",
        "source": "IND-DOM-001",
        "target": "IND-CERT-101",
        "relationship_type": "uses_certificate",
        "confidence_level": "High",
        "confidence_score": 0.94,
        "pivot_followed": true,
        "label": "uses_certificate (High)",
        "evidence": "TLS handshake record shows SHA-256 fingerprint CERT-101."
      }
    ]
  },
  "summary_stats": {
    "total_discovered_indicators": 11,
    "total_relationships": 13,
    "strong_relationships_count": 10,
    "weak_contextual_count": 3,
    "categories_breakdown": {
      "domain": 3,
      "ssl_certificate": 1,
      "phishing_kit": 1,
      "upi_id": 2,
      "phone_number": 1,
      "tracking_id": 1,
      "ip_address": 1,
      "hosting_provider": 1
    },
    "execution_time_ms": 14.2
  },
  "expansion_boundaries": [
    "Stopped expansion at shared IP 192.0.2.10 (Low confidence): co-hosted legitimate site city-library.example excluded from campaign pivoting.",
    "Stopped expansion at hosting provider HOST-PROV-01 (Very Low confidence): shared commercial hosting is non-attributable."
  ]
}
```

---

## 5. `POST /api/case-file/generate`

Generates the structured Case File from an existing `investigation_id` (preferred, avoids re-running traversal) or an inline `indicator_value`.

**Request Body**
```json
{
  "investigation_id": "INV-20261204-0001",
  "include_graph_snapshot": true
}
```

**Response (`200 OK`)**
Returns `CaseFileResponse`:
```json
{
  "case_id": "CASE-20261204-0001",
  "investigation_id": "INV-20261204-0001",
  "generated_at": "2026-12-04T12:51:00Z",
  "export_urls": {
    "json": "/api/case-file/CASE-20261204-0001/export/json",
    "pdf": "/api/case-file/CASE-20261204-0001/export/pdf"
  },
  "case_file": { "...": "Full CaseFileReport object (Sections A-H)" }
}
```

---

## 6. `GET /api/case-file/{case_id}/export/json`

Downloads the structured JSON evidence package (`application/json`, `Content-Disposition: attachment; filename="CASE-....json"`). Matches the exact `case_file` payload used for PDF generation.

---

## 7. `GET /api/case-file/{case_id}/export/pdf`

Downloads the professionally formatted PDF investigation case file (`application/pdf`, `Content-Disposition: attachment; filename="CASE-....pdf"`).

---

## 8. Error Responses (`400` / `404` / `422` / `500`)

```json
{
  "error_code": "INDICATOR_NOT_FOUND",
  "message": "No indicator matching 'unknown.example' exists in the synthetic dataset.",
  "details": {
    "supported_categories": ["domain", "upi_id", "phone_number"]
  },
  "timestamp": "2026-12-04T12:52:00Z"
}
```
