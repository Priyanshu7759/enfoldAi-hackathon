# Finalized Technology Stack & Architecture

## 1. Stack Summary

| Layer | Technology | Version / Spec | Purpose |
| :--- | :--- | :--- | :--- |
| **Backend API** | Python + FastAPI + Uvicorn | Python `3.11+` (tested `3.14`), `fastapi>=0.115`, `uvicorn>=0.34` | High-performance REST API, automatic OpenAPI docs, async request handling |
| **Schema & Contracts** | Pydantic v2 | `pydantic>=2.10` | Strict validation for dataset records, pivot queries, API payloads, and case files |
| **Graph & Pivot Engine** | NetworkX | `networkx>=3.4` | In-memory typed infrastructure graph (`MultiDiGraph` / indexed adjacency) and confidence-gated BFS traversal (<10s SLA) |
| **Report Generation (PDF)** | ReportLab + Matplotlib | `reportlab>=4.2.5`, `matplotlib>=3.10` | Non-technical formatted PDF case files with embedded vector/raster investigation graph diagrams |
| **Report Generation (JSON)** | Python `json` + Pydantic | Standard library + `pydantic` | Deterministic, machine-readable evidence packages synced 1:1 with the PDF output |
| **Frontend UI** | React + TypeScript + Vite | React `19`, TypeScript `5.7+`, Vite `6.1+` | Interactive investigation dashboard and report export workflow |
| **Styling** | Tailwind CSS | `tailwindcss v4` (`@tailwindcss/vite`) | Clean, accessible investigative UI for non-technical personnel |
| **Graph Visualization** | React Flow (`@xyflow/react`) | `^12.4.0` | Interactive node-link graph with category styling, confidence edge coding, and node inspection |
| **Icons** | Lucide React | `^0.475.0` | Crisp indicator-type and status iconography |
| **Data Storage** | Versioned JSON files | `data/world.json`, `data/relationships.json` | Zero-setup portable synthetic dataset loaded and indexed once at backend startup |
| **Evaluation Isolation** | Isolated JSON | `evaluation/answer_key.json` | Ground-truth campaigns and decoy tags; strictly inaccessible to operational backend modules |
| **Testing** | Pytest + HTTPX | `pytest>=8.3`, `httpx>=0.28` | Schema validation, decoy-isolation tests, pivot SLA (<10s) tests, and API contract tests |

## 2. Architectural Principles

1. **Zero External Network Calls**: All lookups resolve against preloaded in-memory indexes built solely from `data/world.json` and `data/relationships.json`.
2. **Answer Key Isolation**: Code under `backend/engine/` and `backend/reports/` must never import, read, or reference `evaluation/answer_key.json`.
3. **Sub-10s Performance Guarantee**:
   - FastAPI builds three O(1) lookup dictionaries on startup (`by_id`, `by_normalized_value`, `by_type`) alongside the NetworkX graph.
   - Pivot traversal applies relationship-specific expansion rules so weak links (`low` / `very_low`) attach 1-hop contextual evidence without triggering outward expansion into unrelated legitimate infrastructure.
4. **Single Source of Truth for Exports**: Both PDF and JSON exports are generated from the exact same `CaseFileReport` Pydantic model so human-readable and machine-readable artifacts never diverge.
