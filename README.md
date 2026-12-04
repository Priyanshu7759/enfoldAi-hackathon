# Scam Intelligence & Investigation Platform

> **From a Single Scam Indicator to an Entire Scam Infrastructure Network**

An explainable, synthetic cyber-threat intelligence platform that pivots from a single suspicious indicator (domain, UPI ID, or phone number) across technical infrastructure relationships, separates strong technical attribution from weak hosting/provider decoys, and generates non-technical, evidence-backed PDF and JSON investigation case files.

---

## 1. Finalized Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS 3 | Fast SPA dashboard, responsive layout, clean investigation UI |
| **Graph Visualization** | `@xyflow/react` (React Flow) + `lucide-react` | Interactive infrastructure network graph with node inspection & edge confidence styling |
| **Backend API** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2 | Modular REST API, schema validation, fast indexed lookups |
| **Graph & Pivot Engine** | NetworkX | Multi-type infrastructure graph construction, confidence-gated BFS/DFS pivoting |
| **Report & PDF Generation** | ReportLab + Python `json` | Structured JSON evidence packages and human-readable PDF case files |
| **Data Storage** | JSON (`data/world.json`, `data/relationships.json`) | Portable synthetic cybercrime dataset; `evaluation/answer_key.json` kept strictly isolated |

---

## 2. Repository Structure

```text
.
├── backend/
│   ├── main.py                     # FastAPI app entry point & route registration
│   ├── generator/                  # Synthetic world, campaign, and decoy generators
│   │   ├── world_generator.py
│   │   ├── campaign_generator.py
│   │   └── decoy_generator.py
│   ├── engine/                     # Pivot Engine, graph builder, confidence & evidence modules
│   │   ├── graph_builder.py
│   │   ├── pivot_engine.py
│   │   ├── confidence_engine.py
│   │   └── evidence_engine.py
│   ├── reports/                    # Automated Case File generation (Summary, Timeline, PDF, JSON)
│   │   ├── case_summary.py
│   │   ├── timeline_generator.py
│   │   ├── pdf_generator.py
│   │   └── json_export.py
│   └── models/
│       └── schemas.py              # Shared Pydantic request/response contracts
├── frontend/                       # React + Vite + Tailwind CSS application
│   ├── src/
│   │   ├── pages/                  # Dashboard, Investigation Workspace, Case File, Sample Explorer
│   │   ├── components/             # Layout, Interactive Graph, Inspector, Evidence Table
│   │   └── services/               # REST API client & sample-mode local adapter
│   └── package.json
├── data/
│   ├── world.json                  # Synthetic indicators (sample / generated world)
│   └── relationships.json            # Synthetic relationships with confidence & evidence
├── evaluation/
│   └── answer_key.json             # Isolated ground-truth campaign mapping (NEVER imported by app)
├── docs/
│   └── api_contract.md             # Finalized REST API request/response specifications
├── requirements.txt
├── run.sh
└── README.md
```

---

## 3. Quick Start (Frontend & Backend)

### Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

The frontend runs on `http://localhost:5173` and proxies `/api/*` requests to `http://localhost:8000`.
When the backend is not running yet, the frontend automatically provides a **Sample Dataset Mode** backed by the sample indicators so all screens, graph interactions, and case file previews can be tested immediately.

### Backend (FastAPI Scaffold)

```bash
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Or use `./run.sh` from the repository root once backend modules are implemented.

---

## 4. Safety & Isolation Rules

- **Fictional Data Only:** `.example` domains, RFC 5737 documentation IPs (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`), placeholder `+91-0000000xxx` numbers, and synthetic `@upi.example` IDs.
- **Infrastructure Only:** Never identifies, locates, or profiles individuals.
- **Answer Key Isolation:** `evaluation/answer_key.json` is strictly for evaluation and is never read or imported by `backend/` or `frontend/`.
- **Evidence-Backed & Honest Confidence:** Every claim maps to a dataset record; weak connections (shared IP/provider) are flagged as contextual rather than campaign proof.
