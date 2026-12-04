# Scam Intelligence & Investigation Platform

> **From a Single Scam Indicator to an Entire Scam Infrastructure Network**

An explainable, synthetic cyber-threat intelligence platform that accepts a single suspicious indicator (**domain**, **UPI ID**, or **phone number**), discovers connected technical infrastructure via a confidence-gated **Pivot Engine (Part A)**, filters out misleading hosting/analytics decoys, and converts findings into an investigator-ready **Automated Case File (Part C)** exportable as **PDF** and **JSON**.

> **Safety & Synthetic World Notice:** All data in this repository is 100% fictional — using `.example` domains, RFC 5737 documentation IP ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), nonfunctional `+91-0000000xxx` phone placeholders, and synthetic `@upi.example` payment handles. The platform performs zero live internet lookups and never identifies or profiles individuals.

### Live Deployment
- **Web Application (Vercel)**: https://scam-intelligence-platform-eight.vercel.app/
- **Backend API (Render)**: https://scam-intelligence-platform-2xh4.onrender.com
- **API Health Check**: https://scam-intelligence-platform-2xh4.onrender.com/api/health
- **Interactive API Docs (Swagger UI)**: https://scam-intelligence-platform-2xh4.onrender.com/docs

---

## A. Project Overview

### Purpose & Problem Statement
Cybercrime operations targeting Indian users (fake e-challans, bank KYC alerts, and courier redelivery scams) rotate visible domains, phone numbers, and payment handles while reusing underlying technical components such as SSL/TLS certificate fingerprints, phishing kits, and analytics tags. However, innocent sites also share hosting IPs, commercial providers, or generic analytics tags with suspicious sites.

This platform automates infrastructure correlation from a single seed indicator while distinguishing **strong technical fingerprints** from **weak contextual overlaps**, then translates technical graph findings into plain-language case files usable by non-technical investigators.

### Key Features
- **Part A — Confidence-Gated Pivot Engine**: NetworkX `MultiDiGraph` with O(1) normalized lookups, deterministic BFS/DFS traversal, relationship-specific confidence thresholds, and structural decoy guards (shared IP, shared hosting provider, off-the-shelf phishing kit non-bridging, and high-fan-out generic tracking tag suppression).
- **Part C — Automated Investigation Case File Generator**: Produces unified 8-section reports (**A.** Executive Summary, **B.** Overview, **C.** Evidence Table, **D.** Relationship Analysis, **E.** Investigation Graph, **F.** Dataset-Backed Timeline, **G.** Recommended Actions, **H.** Limitations & Confidence) in both **JSON** and **ReportLab PDF** (with an embedded NetworkX/Matplotlib graph diagram).
- **Interactive React + React Flow Dashboard**: Indicator search with live autocomplete, interactive graph exploration, node/edge evidence inspector, dataset explorer, and one-click PDF/JSON downloads.

### Supported Seed Indicator Types
- **Domain** (e.g., `echallan-pay-01.example`)
- **UPI ID** (e.g., `trafficfine01@upi.example`)
- **Phone Number** (e.g., `+91-0000000101`)

### Main Technologies
| Layer | Stack |
| :--- | :--- |
| **Backend API** | Python `3.10+`, FastAPI, Uvicorn, Pydantic v2 |
| **Graph & Pivot Engine** | NetworkX (`MultiDiGraph`), deterministic BFS/DFS |
| **Report & PDF Export** | ReportLab, Matplotlib, Pillow, Python `json` |
| **Frontend UI** | React `19`, TypeScript/JSX, Vite `6`, Tailwind CSS `4`, `@xyflow/react` (React Flow), `lucide-react` |
| **Testing** | Pytest, FastAPI `TestClient` / HTTPX |

---

## B. Architecture

![Platform System Architecture](docs/assets/architecture_diagram.png)

```mermaid
flowchart LR
    U["Investigator UI (React + Vite + React Flow)"] -->|POST /api/investigate| API["FastAPI Backend (backend/main.py)"]
    API -->|"O(1) lookup + BFS/DFS"| PE["Part A: Pivot Engine (NetworkX + Policy)"]
    DATA["Synthetic Dataset (data/world.json + relationships.json)"] --> PE
    PE -->|Validated Subgraph + Warnings| CF["Part C: Case File Builder (backend/reports/)"]
    CF -->|POST /api/case-file| U
    CF -->|Consistent 1:1 Export| PDF["ReportLab PDF + Graph PNG"]
    CF -->|Consistent 1:1 Export| JSON["Structured JSON Package"]
    AK["Isolated Ground Truth (evaluation/answer_key.json)"] -.->|"Evaluation Scripts Only (Never Accessed by App)"| EVAL["tests/evaluate_pivot_quality.py & validate_world.py"]
```

### Data Flow (Indicator Submission → Report Generation)
1. **Input & Validation**: Investigator submits a domain, UPI ID, or phone number (treated strictly as untrusted data) to `POST /api/investigate`.
2. **Graph Pivot (Part A)**: `GraphInvestigationEngine` looks up the normalized seed in the in-memory NetworkX graph loaded from `data/world.json` and `data/relationships.json`, traverses qualifying strong/medium edges up to `max_depth`, attaches 1-hop weak hosting edges (`hosted_on_ip`, `hosted_by_provider`) without expanding through them, and enforces decoy guards on `phishing_kit` bridging and high-degree generic `tracking_id` tags.
3. **Evidence Validation**: `validate_investigation_result()` verifies every returned node, edge, and explanation maps directly to dataset records.
4. **Case File Assembly (Part C)**: `POST /api/case-file` converts the cached `InvestigationResult` into a single `CaseFileReport` covering Sections A–H (marking missing timestamps as `"Date not available in dataset"`).
5. **Dual Export**: Both `/api/case-file/export/pdf` and `/api/case-file/export/json` render from the same `CaseFileReport` model so PDF and JSON outputs never diverge.

---

## C. Prerequisites

- **Python**: `3.10` or higher (verified on Python `3.13.5`)
- **Node.js & npm**: Node.js `18+` and `npm` `9+` (verified with `npm 10.9.3` and Vite `6.x`)
- **Git**: For cloning the repository
- No external database, API keys, or internet connectivity are required at runtime.

---

## D. Installation

### 1. Clone the Repository
```bash
git clone https://github.com/Priyanshu7759/enfoldAi-hackathon.git
cd enfoldAi-hackathon
```

### 2. Backend Setup (Python Virtual Environment)
**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Frontend Setup (Node.js Dependencies)
```bash
cd frontend
npm ci
cd ..
```
*(If `npm ci` is unavailable in your environment, `npm install` installs the exact dependencies from `frontend/package-lock.json`.)*

### 4. Environment Configuration & Dataset Setup
- **Environment Variables**: No `.env` file or secret API keys are required for local use. The Vite dev server (`frontend/vite.config.js`) automatically proxies `/api/*` requests to `http://127.0.0.1:8000`, and FastAPI CORS permits `localhost:5173`, `127.0.0.1:5173`, `localhost:4173`, and `127.0.0.1:4173`. For production deployments, optional `ALLOWED_ORIGINS` (comma-separated URLs) and `SERVE_FRONTEND=1` are supported — see [`docs/deployment.md`](docs/deployment.md).
- **Dataset**: The synthetic dataset (`data/world.json` with `432` indicators, `data/relationships.json` with `571` relationships) and isolated ground truth (`evaluation/answer_key.json`) are already committed. To deterministically regenerate them with seed `42`:
  ```bash
  python -m backend.generator.world_generator
  ```

---

## E. Execution

### Option 1: Single-Command Startup
**Linux / macOS / Git Bash:**
```bash
./run.sh
```
**Windows (PowerShell):**
```powershell
.\run.ps1
```

### Option 2: Production Deployment (Docker / VPS / Render + Vercel)
See [`docs/deployment.md`](docs/deployment.md) for `Dockerfile`, `render.yaml`, and Nginx setup instructions.

### Option 3: Two-Terminal Startup (Manual)
**Terminal 1 — Start FastAPI Backend (`http://127.0.0.1:8000`):**
```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Start React + Vite Frontend (`http://127.0.0.1:5173`):**
```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

### Accessing the Application
- **Web Dashboard**: `http://127.0.0.1:5173`
- **Backend API & Interactive OpenAPI Docs**: `http://127.0.0.1:8000/docs`
- **Health Endpoint**: `GET http://127.0.0.1:8000/api/health`

---

## F. Usage Guide

1. **Submit a Seed Indicator**:
   - On the **Investigation Hub**, select Auto-Detect (or Domain / UPI ID / Phone) and enter a seed indicator, or click one of the quick sample seeds:
     - Domain: `echallan-pay-01.example` (Campaign A), `fast-kyc-01.example` (Campaign B), `parcel-track-01.example` (Campaign C)
     - UPI ID: `trafficfine01@upi.example`, `kycverify01@upi.example`, `parcelpay01@upi.example`
     - Phone: `+91-0000000101`, `+91-0000000201`, `+91-0000000301`
2. **Interpret Pivot Graph & Connections**:
   - **Solid edges** represent strong/corroborating technical pivots (`uses_certificate`, `uses_phishing_kit`, `contains_tracking_id`, `references_upi`, `references_phone`, `references_email`).
   - **Dashed amber/gray edges** represent low-confidence contextual links (`hosted_on_ip`, `hosted_by_provider`, or generic multi-site tracking tags like `TRACK-900`) where expansion deliberately stopped.
   - Click any node or edge to inspect its raw evidence, confidence score, and observation timestamp in the **Indicator Inspector**.
3. **Generate & Export Case Files**:
   - Click **Generate Case File** to view all 8 sections (**A–H**) in plain language.
   - Click **Download PDF** or **Download JSON** to export the report. Sample generated outputs from the actual application are included under [`docs/sample_outputs/`](docs/sample_outputs/).

---

## G. Testing

### Run Full Automated Test Suite
```bash
pytest tests/ -v
```
Expected result: **`44 passed`** covering:
- `tests/test_graph_engine.py` (`13` tests): graph construction, BFS/DFS determinism, confidence thresholds, cycle/depth limits, duplicate evidence merging, malformed/missing confidence rejection.
- `tests/test_case_file_generation.py` (`4` tests): all 8 Case File sections, `"Date not available in dataset"` missing-date handling, PDF/JSON export consistency, FastAPI router endpoints.
- `tests/test_end_to_end_integration.py` (`27` tests): all 3 hidden campaigns across domain/UPI/phone seeds, Decoys 1–4 false-positive prevention, HTTP `400`/`404` validation, untrusted prompt-injection safety, `<10s` performance SLA.

### Run Synthetic World & Pivot Quality Validation
```bash
python backend/generator/validate_world.py
python tests/evaluate_pivot_quality.py
python tests/audit_dataset_evidence.py
```
Expected results:
- `validate_world.py`: All **13** checks `[PASS]` (432 indicators, 571 relationships, 3 campaigns, 4 decoy types, RFC 5737 & `.example` compliance, generator determinism, and `answer_key` operational isolation).
- `evaluate_pivot_quality.py`: `84/84` campaign seeds run in `< 5 ms` max latency, `0` legitimate node leaks (`runs_leaking_legitimate_nodes: 0`), and `0` Case File explanation gaps.

### Verify Frontend Production Build
```bash
cd frontend
npm run build
```
Expected result: `vite build` succeeds cleanly with `0` errors.

---

## H. Known Limitations & Assumptions

1. **Synthetic Environment Only**: All domains (`.example`), IPs (RFC 5737), phone placeholders (`+91-0000000xxx`), and UPI handles (`@upi.example`) are fictional; no live DNS, WHOIS, TLS, or payment lookups are performed.
2. **Infrastructure Correlation vs. Human Attribution**: High-confidence links indicate technical reuse across websites/payment configurations and never identify or profile real individuals.
3. **Cross-Campaign Shared Phishing Kit Context**: `KIT-ECHALLAN` is intentionally shared by one Campaign B domain (`bank-kyc-update-05.example`, Decoy 2) to test structural non-bridging. The Pivot Engine records `KIT-ECHALLAN` as a 1-hop technical signature with an explicit caveat warning and does not traverse outward across campaigns.
4. **Missing Dataset Timestamps**: `47` indicators and `46` relationships intentionally omit dates (`null`) to test honest reporting; Section F labels these `"Date not available in dataset"` rather than fabricating timelines.
5. **In-Memory Investigation Cache**: Investigation and Case File caches live in FastAPI process memory; restarting the backend clears cached `case_id` lookups unless re-submitted via `POST /api/case-file` or `POST /api/case-file/export/pdf`.

---

## Synthetic Dataset, Answer Key Isolation & Redistribution

- **Operational Dataset**: [`data/world.json`](data/world.json) (`432` indicators) and [`data/relationships.json`](data/relationships.json) (`571` relationships).
- **Ground-Truth Answer Key**: Stored separately in [`evaluation/answer_key.json`](evaluation/answer_key.json) (`campaigns`, `legitimate`, `decoys`). Operational backend modules (`backend/main.py`, `backend/engine/*`, `backend/reports/*`) and `frontend/` **never** import, read, or expose `evaluation/answer_key.json` (enforced by `validate_world.py`). It is used solely by evaluation scripts (`tests/evaluate_pivot_quality.py`, `tests/test_end_to_end_integration.py`, `backend/generator/validate_world.py`).
- **Licensing & Redistribution**: All synthetic data, documentation, and source code in this repository are provided strictly for educational, research, and cybercrime investigation workflow demonstration purposes within this fictional sandbox. Do not deploy against live external infrastructure without explicit authorization.

---

## Application Screenshots & Walkthrough Video

- **End-to-End Walkthrough Video (Single Test Case `echallan-pay-01.example`)**: [`docs/assets/demo_walkthrough.mp4`](docs/assets/demo_walkthrough.mp4) (`31.9s`, `1440×900`)
- **Investigation Hub (Main Interface)**: ![Investigation Hub](docs/assets/ui_dashboard.png)
- **Pivot Graph & Infrastructure Analysis**: ![Pivot Graph](docs/assets/ui_investigation_graph.png)
- **Automated Case File & Export View**: ![Automated Case File](docs/assets/ui_case_file.png)

Additional documentation:
- [`docs/api_contract.md`](docs/api_contract.md) — REST API specification
- [`docs/case_file_spec.md`](docs/case_file_spec.md) — Case File section specification
- [`docs/evidence_review_and_fields.md`](docs/evidence_review_and_fields.md) — Dataset evidence audit & report contract
- [`docs/pivot_evaluation_report.md`](docs/pivot_evaluation_report.md) — Pivot Engine evaluation report
- [`docs/sample_outputs/`](docs/sample_outputs/) — Real exported investigation JSON, Case File JSON, and PDF report
