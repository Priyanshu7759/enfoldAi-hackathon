# Scam Intelligence & Investigation Platform

> **From a Single Scam Indicator to an Entire Scam Infrastructure Network**

An explainable, synthetic cyber-threat intelligence platform that pivots from a single suspicious indicator (domain, UPI ID, or phone number) across technical infrastructure relationships, separates strong technical attribution from weak hosting/provider and generic-tracker decoys, and generates non-technical, evidence-backed PDF and JSON investigation case files.

---

## 1. Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS 3 | Investigation Hub, Pivot Graph Workspace, Sample Indicators Explorer, Case File Viewer |
| **Graph Visualization** | `@xyflow/react` (React Flow) + `lucide-react` | Interactive infrastructure network graph with radial/hierarchy layouts, confidence styling & node inspector |
| **Backend API** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2 | Indexed indicator lookup, input validation, REST API (`< 10s` SLA), and Case File orchestration |
| **Pivot Engine (Part A)** | NetworkX (`backend/engine/`) | Confidence-gated BFS/DFS traversal, duplicate-edge merging, evidence validation, and decoy boundary guards |
| **Case File & Exports (Part C)** | ReportLab + Matplotlib + Python `json` (`backend/reports/`) | Plain-language Sections A–H, dataset-backed timeline, ReportLab PDF with embedded NetworkX graph PNG, and consistent JSON export |
| **Synthetic World** | Deterministic Generator (`backend/generator/`, `seed=42`) | 432 indicators, 571 relationships, 3 hidden campaigns, 4 decoy types, and isolated `evaluation/answer_key.json` |

---

## 2. Synthetic Dataset & Decoy Design

- **World Files:** `data/world.json` (`432` indicators) and `data/relationships.json` (`571` relationships).
- **Hidden Campaigns (120 campaign indicators):**
  - **Campaign A:** Fake E-Challan Scam (`echallan-pay-01.example`, `trafficfine01@upi.example`, `+91-0000000101`, etc.)
  - **Campaign B:** Fake Bank KYC Scam (`fast-kyc-01.example`, `kycverify01@upi.example`, `+91-0000000201`, etc.)
  - **Campaign C:** Fake Courier Scam (`parcel-track-01.example`, `parcelpay01@upi.example`, `+91-0000000301`, etc.)
- **Decoy Infrastructure (False-Positive Prevention):**
  - **Decoy 1 (Shared Hosting IP):** `192.0.2.11` co-hosts `echallan-pay-01.example` alongside legitimate sites (`citybookshop.example`, `greenvalleyclinic.example`, `localbakery.example`, `sunrisecafe.example`).
  - **Decoy 2 (Shared Phishing Kit):** `KIT-ECHALLAN` is reused by `bank-kyc-update-05.example` without bridging Campaign A and Campaign B domains together.
  - **Decoy 3 (Shared Hosting Provider):** `PROV-BHARATCLOUD` hosts unrelated legitimate and scam websites (`very_low` attribution confidence).
  - **Decoy 4 (Generic Multi-Site Tracker):** `TRACK-900` (`multi_site_analytics`, degree 34) is contextualized without expanding into 32 unrelated legitimate websites.
- **Ground-Truth Answer Key:** `evaluation/answer_key.json` is strictly isolated from `backend/engine/`, `backend/reports/`, `backend/main.py`, and `frontend/`.

---

## 3. Repository Structure

```text
.
├── backend/
│   ├── main.py                     # Integrated FastAPI entry point & REST routes
│   ├── generator/                  # Deterministic synthetic world, campaign, decoy & validator
│   ├── engine/                     # NetworkX Pivot Engine, confidence policy & evidence engine
│   ├── reports/                    # Case-File builder, timeline, ReportLab PDF & JSON export
│   └── models/
│       └── schemas.py              # Unified Pydantic v2 schemas
├── frontend/
│   ├── src/
│   │   ├── pages/                  # Dashboard, Sample Indicators, Pivot Graph, Case File
│   │   ├── components/             # Layout, SearchBar, InvestigationGraph, Inspector, EvidenceTable
│   │   └── services/               # REST API client & sample-mode adapter
│   └── package.json
├── data/
│   ├── world.json                  # 432 synthetic indicators
│   └── relationships.json            # 571 synthetic relationships
├── evaluation/
│   └── answer_key.json             # Isolated ground-truth evaluation reference
├── tests/
│   ├── test_graph_engine.py        # Pivot Engine unit & evidence tests (13 tests)
│   ├── test_case_file_generation.py # Part C Case File & export tests (4 tests)
│   ├── test_end_to_end_integration.py # Full pipeline, decoy, error & SLA tests (27 tests)
│   └── evaluate_pivot_quality.py   # 84-seed campaign leak & SLA evaluator
├── docs/
│   └── api_contract.md             # REST API contract documentation
├── requirements.txt
├── run.sh                          # Linux/macOS single-command startup
├── run.ps1                         # Windows PowerShell single-command startup
└── README.md
```

---

## 4. Setup & Single-Command Startup

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### Install Dependencies (First Run)
```bash
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

### Run Full Application (Single Command)
- **Linux / macOS / Git Bash:**
  ```bash
  ./run.sh
  ```
- **Windows PowerShell:**
  ```powershell
  .\run.ps1
  ```
- Frontend UI: `http://127.0.0.1:5173` (proxies `/api/*` to FastAPI)
- Backend API & Swagger Docs: `http://127.0.0.1:8000/docs`

---

## 5. Verification & Test Commands

```bash
# Run all automated unit, Case File, and end-to-end integration tests (44 tests)
python -m pytest tests/test_graph_engine.py tests/test_case_file_generation.py tests/test_end_to_end_integration.py -v

# Validate synthetic world integrity & answer-key isolation (13 checks)
python -m backend.generator.validate_world

# Evaluate Pivot Engine SLA & decoy leak metrics across all 84 campaign seeds
python tests/evaluate_pivot_quality.py

# Build React frontend for production
cd frontend && npm run build
```

---

## 6. Mandatory Safety & Non-Attribution Rules

- **Fictional Data Only:** `.example` domains, RFC 5737 IPs (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`), placeholder `+91-0000000xxx` numbers, and synthetic `@upi.example` IDs.
- **Infrastructure Only:** Maps technical infrastructure only; never identifies, locates, or profiles individuals.
- **Untrusted Input Handling:** User inputs and metadata strings are treated strictly as data and sanitized before rendering.
- **Evidence-Backed Claims:** Every finding, timeline date, and recommended action maps to a dataset record; missing dates are explicitly labeled `"Date not available in dataset"`.
