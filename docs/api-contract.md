# REST API Contract

Base URL (local development): `http://127.0.0.1:8000`
API Prefix: `/api/v1`

All request/response models are formally defined in `backend/models/schemas.py` and mirrored in `frontend/src/types/api.ts`.

---

## 1. `GET /api/v1/health`

Checks service readiness, preloaded dataset counts, and Pivot Engine initialization status.

### Response `200 OK`
```json
{
  "status": "ok",
  "dataset_loaded": true,
  "dataset_type": "sample",
  "total_indicators": 31,
  "total_relationships": 36,
  "supported_seed_types": ["domain", "upi_id", "phone_number"],
  "engine_ready": true
}
```

---

## 2. `GET /api/v1/indicators/search`

Searches indexed indicators in `data/world.json` for dashboard autocomplete and quick lookup.

### Query Parameters
| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | required | Case-insensitive substring (e.g., `echallan`, `@upi.example`, `+91-0000000101`) |
| `type` | `IndicatorType` | `null` | Optional filter (`domain`, `upi_id`, `phone_number`, etc.) |
| `limit` | `integer` | `15` | Max results (`1..50`) |

### Response `200 OK`
```json
{
  "query": "echallan",
  "total_matches": 2,
  "results": [
    {
      "id": "IND-DOM-001",
      "type": "domain",
      "value": "echallan-pay.example",
      "status": "active",
      "first_seen": "2026-11-18T09:15:00Z"
    }
  ]
}
```

---

## 3. `POST /api/v1/investigations/pivot` (Part A – Pivot Engine)

Executes confidence-gated graph pivoting from a single seed indicator (`domain`, `upi_id`, or `phone_number`).

### Request Body
```json
{
  "seed_value": "echallan-pay.example",
  "seed_type": "domain",
  "max_depth": 4,
  "include_weak_context": true
}
```
- `seed_type` is optional; if omitted, the engine resolves the seed by normalized value and enforces that it is a supported seedable category (`domain`, `upi_id`, `phone_number`).

### Response `200 OK`
```json
{
  "investigation_id": "INV-20261204-0001",
  "created_at": "2026-12-04T12:55:00Z",
  "execution_time_ms": 14.8,
  "seed_indicator": {
    "id": "IND-DOM-001",
    "type": "domain",
    "value": "echallan-pay.example",
    "status": "active",
    "first_seen": "2026-11-18T09:15:00Z",
    "last_seen": "2026-11-29T18:40:00Z",
    "metadata": {
      "page_title": "Parivahan E-Challan Online Fine Payment"
    },
    "tags": ["traffic-fine-lure"],
    "hop_distance": 0,
    "is_seed": true,
    "highest_confidence_level": "high",
    "highest_confidence_score": 1.0,
    "connection_role": "seed"
  },
  "summary_stats": {
    "total_discovered_indicators": 11,
    "total_discovered_relationships": 12,
    "indicators_by_type": {
      "domain": 3,
      "ssl_certificate": 1,
      "phishing_kit": 1,
      "tracking_id": 1,
      "upi_id": 2,
      "phone_number": 1,
      "email": 1,
      "ip_address": 1
    },
    "relationships_by_confidence": {
      "high": 10,
      "medium": 1,
      "low": 1
    },
    "weak_context_nodes_count": 1,
    "suppressed_weak_expansions_count": 2
  },
  "indicators": ["..."],
  "relationships": ["..."],
  "reasoning_chains": [
    {
      "target_indicator_id": "IND-DOM-002",
      "target_value": "parivahan-fine-portal.example",
      "target_type": "domain",
      "hop_count": 2,
      "path_confidence": "high",
      "steps": [
        {
          "from_indicator_id": "IND-DOM-001",
          "from_value": "echallan-pay.example",
          "relationship_type": "USES_CERTIFICATE",
          "to_indicator_id": "IND-CERT-001",
          "to_value": "CERT-101",
          "confidence_level": "high",
          "reason": "Both records reference exact certificate fingerprint CERT-101."
        }
      ]
    }
  ],
  "graph": {
    "nodes": [
      {
        "id": "IND-DOM-001",
        "type": "domain",
        "label": "echallan-pay.example",
        "is_seed": true,
        "hop_distance": 0,
        "confidence_level": "high",
        "connection_role": "seed",
        "metadata": {}
      }
    ],
    "edges": [
      {
        "id": "REL-001",
        "source": "IND-DOM-001",
        "target": "IND-CERT-001",
        "relationship_type": "USES_CERTIFICATE",
        "label": "USES_CERTIFICATE (high)",
        "confidence_level": "high",
        "confidence_score": 0.90,
        "is_weak_context": false,
        "pivot_traversed": true
      }
    ]
  },
  "contextual_warnings": [
    "IP 192.0.2.10 is attached as low-confidence hosting context; co-hosted domains were not expanded automatically."
  ]
}
```

### Error Responses
- `404 Not Found` (`INDICATOR_NOT_FOUND`): Seed value does not exist in `data/world.json`.
- `422 Unprocessable Entity` (`UNSUPPORTED_SEED_TYPE`): Seed resolves to a non-seedable indicator type (e.g., `ip_address` or `ssl_certificate`).

---

## 4. `POST /api/v1/reports/generate` (Part C – Case File Generator)

Builds a structured, evidence-backed `CaseFileReport` from a completed `investigation_id` (or runs pivot + report in one step when `seed_value` is supplied).

### Request Body
```json
{
  "investigation_id": "INV-20261204-0001",
  "investigator_note": "Initial intake review from synthetic e-challan complaint."
}
```

### Response `200 OK`
Returns the full `CaseFileReport` JSON containing:
- `overview` (Case ID, investigation ID, seed, counts, categories, overall confidence)
- `executive_summary` (non-technical plain-language summary)
- `evidence_table` (traceable rows grouped by `strong_technical`, `corroborating`, `weak_contextual`)
- `relationship_analysis` (plain-language chain narratives)
- `investigation_graph` (nodes + edges synced with the pivot output)
- `timeline` (chronological events strictly from dataset timestamps; marks `"Date unavailable"` when missing)
- `recommended_actions` (at least 3 evidence-backed actions when supported; never fabricated)
- `confidence_and_limitations` (strong vs. weak links, unverified gaps, non-attribution boundaries)
- `export_links`:
  ```json
  {
    "json": "/api/v1/reports/CASE-20261204-0001/export/json",
    "pdf": "/api/v1/reports/CASE-20261204-0001/export/pdf"
  }
  ```

---

## 5. `GET /api/v1/reports/{case_id}/export/json`

Downloads the structured JSON evidence package (`CaseFileReport`).
- **Headers**: `Content-Type: application/json`, `Content-Disposition: attachment; filename="<case_id>.json"`
- **Errors**: `404 Not Found` (`CASE_NOT_FOUND`)

---

## 6. `GET /api/v1/reports/{case_id}/export/pdf`

Downloads the human-readable PDF investigation report generated via ReportLab from the exact same `CaseFileReport` object.
- **Headers**: `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="<case_id>.pdf"`
- **Errors**: `404 Not Found` (`CASE_NOT_FOUND`)

---

## 7. Standardized Error Format

All non-2xx application errors return:
```json
{
  "error_code": "INDICATOR_NOT_FOUND",
  "message": "No indicator matching 'unknown.example' was found in the synthetic dataset.",
  "details": {
    "seed_value": "unknown.example"
  }
}
```
