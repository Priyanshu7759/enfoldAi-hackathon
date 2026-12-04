"""FastAPI entrypoint skeleton aligned with the defined API contract.

Full Pivot Engine (Part A) and Case File Generator (Part C) implementations
will plug into these endpoints.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.models.schemas import (
    CaseFileReport,
    GenerateReportRequest,
    HealthResponse,
    IndicatorSearchItem,
    IndicatorSearchResponse,
    IndicatorType,
    PivotInvestigationResponse,
    PivotRequest,
    SEEDABLE_INDICATOR_TYPES,
    WorldDataset,
    RelationshipsDataset,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

app = FastAPI(
    title="Scam Intelligence & Investigation Platform API",
    version="0.1.0",
    description=(
        "Synthetic cybercrime infrastructure Pivot Engine (Part A) and "
        "Automated Case File Generator (Part C)."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_datasets() -> tuple[WorldDataset | None, RelationshipsDataset | None]:
    world_path = DATA_DIR / "world.json"
    rel_path = DATA_DIR / "relationships.json"
    if not world_path.exists() or not rel_path.exists():
        return None, None
    world = WorldDataset.model_validate_json(world_path.read_text(encoding="utf-8"))
    rels = RelationshipsDataset.model_validate_json(rel_path.read_text(encoding="utf-8"))
    return world, rels


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def get_health() -> HealthResponse:
    """Return service and dataset readiness without exposing evaluation data."""
    world, rels = _load_datasets()
    return HealthResponse(
        status="ok" if world and rels else "degraded",
        dataset_loaded=bool(world and rels),
        dataset_type=world.dataset_type if world else None,
        total_indicators=world.indicator_count if world else 0,
        total_relationships=rels.relationship_count if rels else 0,
        supported_seed_types=sorted(SEEDABLE_INDICATOR_TYPES, key=lambda t: t.value),
        engine_ready=False,
    )


@app.get("/api/v1/indicators/search", response_model=IndicatorSearchResponse, tags=["indicators"])
def search_indicators(
    q: str = Query(..., min_length=1, description="Substring to search indicator values"),
    type: IndicatorType | None = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
) -> IndicatorSearchResponse:
    """Search synthetic indicators stored in data/world.json."""
    world, _ = _load_datasets()
    if not world:
        raise HTTPException(status_code=503, detail="Dataset not loaded")

    needle = q.strip().lower()
    matches = [
        IndicatorSearchItem(
            id=ind.id,
            type=ind.type,
            value=ind.value,
            status=ind.status,
            first_seen=ind.first_seen,
        )
        for ind in world.indicators
        if needle in ind.value.lower() and (type is None or ind.type == type)
    ]
    return IndicatorSearchResponse(
        query=q,
        total_matches=len(matches),
        results=matches[:limit],
    )


@app.post("/api/v1/investigations/pivot", response_model=PivotInvestigationResponse, tags=["pivot"])
def run_pivot_investigation(request: PivotRequest) -> PivotInvestigationResponse:
    """Endpoint contract for Part A Pivot Engine (implementation pending)."""
    raise HTTPException(
        status_code=501,
        detail={
            "error_code": "NOT_IMPLEMENTED",
            "message": "Pivot Engine implementation (Part A) is not wired yet.",
            "requested_seed": request.seed_value,
        },
    )


@app.post("/api/v1/reports/generate", response_model=CaseFileReport, tags=["reports"])
def generate_case_file(request: GenerateReportRequest) -> CaseFileReport:
    """Endpoint contract for Part C Case File Generator (implementation pending)."""
    raise HTTPException(
        status_code=501,
        detail={
            "error_code": "NOT_IMPLEMENTED",
            "message": "Case File Generator (Part C) is not wired yet.",
            "investigation_id": request.investigation_id,
        },
    )


@app.get("/api/v1/reports/{case_id}/export/json", tags=["reports"])
def export_case_json(case_id: str) -> dict:
    """Endpoint contract for JSON case file download."""
    raise HTTPException(
        status_code=501,
        detail={"error_code": "NOT_IMPLEMENTED", "case_id": case_id},
    )


@app.get("/api/v1/reports/{case_id}/export/pdf", tags=["reports"])
def export_case_pdf(case_id: str) -> dict:
    """Endpoint contract for PDF case file download."""
    raise HTTPException(
        status_code=501,
        detail={"error_code": "NOT_IMPLEMENTED", "case_id": case_id},
    )
