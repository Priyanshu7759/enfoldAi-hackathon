# Scam Intelligence & Investigation Platform

> **From a Single Scam Indicator to an Entire Scam Infrastructure Network**

An explainable, synthetic cyber-threat intelligence platform that pivots from a single suspicious indicator (domain, UPI ID, or phone number) across connected technical infrastructure and generates an investigator-ready **PDF & JSON Case File**.

> **Safety Notice:** This project operates **100% inside a synthetic dataset** using `.example` domains, RFC 5737 documentation IP ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), and nonfunctional `+91-000000XXXX` phone placeholders. It performs zero live internet lookups and never attributes activity to real individuals.

---

## Repository Structure

```text
.
├── backend/
│   ├── main.py                     # FastAPI app & REST endpoint contracts
│   ├── generator/                  # Synthetic world, campaign, and decoy generators
│   ├── engine/                     # Graph builder, pivot, confidence, and evidence engines (Part A)
│   ├── reports/                    # Case summary, timeline, PDF & JSON generators (Part C)
│   └── models/
│       └── schemas.py              # Pydantic v2 schemas for data, API, and case files
├── frontend/
│   ├── package.json                # React 19 + Vite + Tailwind CSS v4 + React Flow (@xyflow/react)
│   └── src/
│       ├── pages/
│       ├── components/
│       ├── services/
│       └── types/api.ts            # TypeScript contracts mirroring backend/models/schemas.py
├── data/
│   ├── world.json                  # Synthetic indicators (currently 35-indicator sample dataset)
│   └── relationships.json          # Directed typed relationships + confidence + evidence
├── evaluation/
│   └── answer_key.json             # Isolated ground-truth campaigns & decoys (never accessed by engine)
├── docs/
│   ├── architecture-and-stack.md   # Finalized technology stack & architectural rules
│   ├── data-format-spec.md         # Data, indicator, relationship, and campaign specification
│   └── api-contract.md             # REST API request/response contracts
├── tests/
│   └── validate_sample_data.py     # Integrity & safety validation script
├── requirements.txt
├── run.sh                          # Single-command startup skeleton
└── README.md
```

---

## Current Milestone (Architecture, Contracts & Sample Dataset)

- **Data & Campaign Schemas:** Defined in [`docs/data-format-spec.md`](docs/data-format-spec.md) and [`backend/models/schemas.py`](backend/models/schemas.py).
- **Technology Stack:** Finalized in [`docs/architecture-and-stack.md`](docs/architecture-and-stack.md) (FastAPI, NetworkX, ReportLab, React + Vite + Tailwind + React Flow).
- **API Request/Response Contracts:** Defined in [`docs/api-contract.md`](docs/api-contract.md), [`backend/models/schemas.py`](backend/models/schemas.py), and [`frontend/src/types/api.ts`](frontend/src/types/api.ts).
- **Sample Dataset:** Populated in [`data/world.json`](data/world.json) (35 indicators across all 9 types), [`data/relationships.json`](data/relationships.json) (45 relationships), and isolated [`evaluation/answer_key.json`](evaluation/answer_key.json) (3 campaigns + 3+ decoy types).

---

## Validation & Quick Start

Validate sample dataset integrity and safety constraints:

```bash
python3 tests/validate_sample_data.py
```

Install backend dependencies and run the API skeleton:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```
