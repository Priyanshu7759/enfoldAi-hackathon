# REST API Contract

Base URL (local development): `http://127.0.0.1:8000`
API Prefix: `/api/v1`

All request/response models are formally defined in `backend/models/schemas.py`, policy rules in `backend/engine/policy.py`, and TypeScript types in `frontend/src/types/api.ts`.

---

## 1. `GET /api/v1/health`

Checks service readiness, preloaded dataset counts, and Pivot Engine initialization status.

### Response `200 OK`
```json
{
  "status": "ok",
  "dataset_loaded": true,
  "total_indicators": 420,
  "total_relationships": 510,
  "supported_seed_types": ["domain", "phone", "upi"],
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
| `type` | `IndicatorType` | `null` | Optional filter (`domain`, `upi`, `phone`, etc.) |
| `limit` | `integer` | `15` | Max results (`1..50`) |

---

## 3. `POST /api/v1/investigations/pivot` (Part A – Pivot Engine)

Executes confidence-gated graph pivoting from a single seed indicator (`domain`, `upi`, or `phone`).

### Request Body
```json
{
  "seed_value": "echallan-pay-01.example",
  "seed_type": "domain",
  "max_depth": 4,
  "include_weak_context": true
}
```

### Response `200 OK`
Returns `PivotInvestigationResponse` containing `investigation_id`, `created_at`, `execution_time_ms`, `seed_indicator`, `summary_stats`, `indicators`, `relationships`, `reasoning_chains`, `graph` (`nodes` + `edges`), and `contextual_warnings`.

### Error Responses
- `404 Not Found` (`INDICATOR_NOT_FOUND`): Seed value does not exist in `data/world.json`.
- `422 Unprocessable Entity` (`UNSUPPORTED_SEED_TYPE`): Seed resolves to a non-seedable indicator type.

---

## 4. `POST /api/v1/reports/generate` (Part C – Case File Generator)

Builds a structured, evidence-backed `CaseFileReport` from a completed `investigation_id` (or `seed_value`).

---

## 5. `GET /api/v1/reports/{case_id}/export/json`

Downloads the structured JSON evidence package (`CaseFileReport`).

---

## 6. `GET /api/v1/reports/{case_id}/export/pdf`

Downloads the human-readable PDF investigation report generated via ReportLab from the exact same `CaseFileReport` object.
