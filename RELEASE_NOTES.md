# Release v1.0.0 — Scam Intelligence & Investigation Platform

## Summary
First complete release integrating the deterministic synthetic cybercrime world generator, confidence-gated Pivot Engine (Part A), automated 8-section Case File generator with PDF/JSON exports (Part C), and interactive React + React Flow investigation dashboard.

## Major Features & Improvements
- **Deterministic Synthetic Environment (`432` indicators, `571` relationships)**:
  - Models 3 hidden scam campaigns (Fake E-Challan, Fake Bank KYC, Fake Courier) and 4 decoy types (shared hosting IP, shared phishing kit, shared commercial provider, generic multi-site tracking ID).
  - Enforces strict synthetic data safety (`.example` domains, RFC 5737 IPs, `+91-0000000xxx` phone placeholders, `@upi.example` VPAs) and keeps `evaluation/answer_key.json` completely isolated from operational code.
- **Part A — Pivot Engine (`backend/engine/`)**:
  - NetworkX `MultiDiGraph` with O(1) normalized lookups, deterministic BFS/DFS traversal (`< 5 ms` query latency across all 84 campaign seeds), relationship-specific confidence thresholds, and structural decoy guards preventing weak-link and multi-site tracking tag leaks (`0` legitimate leaks).
- **Part C — Automated Case File Generator (`backend/reports/`)**:
  - Generates unified 8-section reports (Executive Summary, Overview, Evidence Table, Relationship Analysis, Investigation Graph, Chronological Timeline with `"Date not available in dataset"` fallback, Recommended Actions, and Limitations & Confidence) exported consistently as **JSON** and **ReportLab PDF** with an embedded NetworkX/Matplotlib graph diagram.
- **Interactive Frontend (`frontend/`)**:
  - React 19 + Vite 6 + Tailwind CSS + React Flow dashboard with search autocomplete, radial/hop graph layouts, node/edge evidence inspector, dataset explorer, and one-click PDF/JSON exports.
- **Final Stabilization & QA**:
  - Fixed operational `answer_key` isolation checks (`validate_world.py`: `13/13` checks passing), fixed `validate_world.py` standalone `sys.path` resolution, polished frontend metadata cards & navigation labels, enhanced PDF graph layout & truncation notes, added `README.md`, architecture diagram, live screenshots (`docs/assets/`), and verified sample outputs (`docs/sample_outputs/`).

## Verification Summary
- `pytest tests/ -v`: `44 passed` (graph engine, Case File generation & exports, end-to-end integration).
- `python backend/generator/validate_world.py`: `13/13` `[PASS]`.
- `python tests/evaluate_pivot_quality.py`: `84/84` seeds evaluated (`2.14 ms` max latency, `0` legitimate node leaks).
- `cd frontend && npm run build`: clean production bundle.
- Verified clean clone installation into an isolated Python `.venv` and fresh `npm ci`.

## Known Limitations
- Operates strictly within the fictional synthetic dataset; performs no live DNS/WHOIS/TLS/payment lookups.
- Maps technical infrastructure only and never identifies or profiles individuals.
- Shared phishing kit `KIT-ECHALLAN` is recorded as a 1-hop technical signature with a cross-campaign caveat warning without bridging outward across campaigns.
- `47` indicators and `46` relationships omit timestamps intentionally to validate non-fabricated timeline reporting (`"Date not available in dataset"`).
