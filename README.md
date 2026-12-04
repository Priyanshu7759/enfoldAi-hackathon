# Scam Intelligence & Investigation Platform

> **From a Single Scam Indicator to an Entire Scam Infrastructure Network**

An explainable, synthetic cyber-threat intelligence platform that pivots from a single suspicious indicator (`domain`, `upi`, or `phone`) across connected technical infrastructure and generates an investigator-ready **PDF & JSON Case File**.

> **Safety Notice:** This project operates **100% inside a synthetic dataset** using `.example` domains, RFC 5737 documentation IP ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), and nonfunctional `+91-0000000NNN` phone placeholders. It performs zero live internet lookups and never attributes activity to real individuals.

---

## Repository Structure

```text
.
├── backend/
│   ├── main.py                     # FastAPI app & REST endpoint contracts
│   ├── generator/                  # Deterministic synthetic world generator (stdlib only)
│   │   ├── campaign_generator.py
│   │   ├── decoy_generator.py
│   │   ├── world_generator.py
│   │   └── validate_world.py
│   ├── engine/                     # Pivot Engine & confidence policy (Part A)
│   │   └── policy.py
│   ├── reports/                    # Automated Case File modules (Part C)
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
│   ├── sample/                     # Reference sample JSON files
│   ├── world.json                  # Generated 432-indicator synthetic world
│   └── relationships.json          # Generated 571 relationships with POLICY confidence
├── evaluation/
│   └── answer_key.json             # Isolated ground-truth campaigns & decoys (never accessed by engine)
├── docs/
│   ├── architecture-and-stack.md   # Finalized technology stack & architectural rules
│   ├── data-format-spec.md         # Data, indicator, relationship, and campaign specification
│   └── api-contract.md             # REST API request/response contracts
├── tests/
│   └── validate_sample_data.py
├── requirements.txt
├── run.sh
└── README.md
```

---

## Synthetic World Generation & Validation

Generate the deterministic synthetic dataset (`seed=42`, Python 3.11+ standard library only):

```bash
python3 -m backend.generator.world_generator
```

Validate all dataset, connectivity, decoy, safety, determinism, and isolation checks:

```bash
python3 -m backend.generator.validate_world
```
