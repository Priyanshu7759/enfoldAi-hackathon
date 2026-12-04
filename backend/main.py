"""FastAPI application entry point and API route definitions (scaffold for team integration)."""

import json
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.models.schemas import (
    CaseFileRequest,
    CaseFileResponse,
    HealthResponse,
    IndicatorSuggestion,
    InvestigateRequest,
    InvestigateResponse,
    SeedIndicatorType,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
WORLD_PATH = DATA_DIR / "world.json"
RELATIONSHIPS_PATH = DATA_DIR / "relationships.json"

app = FastAPI(
    title="Scam Intelligence & Investigation Platform API",
    version="0.1.0",
    description="API contract scaffold for Pivot Engine (Part A) and Automated Case File Generation (Part C).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    world = _load_json(WORLD_PATH)
    relationships = _load_json(RELATIONSHIPS_PATH)
    indicators = world.get("indicators", [])
    rels = relationships.get("relationships", [])
    return HealthResponse(
        status="ok",
        dataset_loaded=bool(indicators),
        total_indicators=len(indicators),
        total_relationships=len(rels),
        supported_seed_types=[
            SeedIndicatorType.DOMAIN,
            SeedIndicatorType.UPI_ID,
            SeedIndicatorType.PHONE,
        ],
    )


@app.get("/api/indicators/suggestions", response_model=List[IndicatorSuggestion])
def list_indicator_suggestions(
    q: str = Query(default="", description="Optional substring filter"),
    type: Optional[SeedIndicatorType] = Query(default=None),
) -> List[IndicatorSuggestion]:
    world = _load_json(WORLD_PATH)
    supported_types = {t.value for t in SeedIndicatorType}
    query_lower = q.strip().lower()

    results: List[IndicatorSuggestion] = []
    for item in world.get("indicators", []):
        if item.get("type") not in supported_types:
            continue
        if type and item.get("type") != type.value:
            continue
        if query_lower and query_lower not in item.get("value", "").lower() and query_lower not in item.get("label", "").lower():
            continue
        results.append(
            IndicatorSuggestion(
                id=item["id"],
                type=item["type"],
                value=item["value"],
                label=item.get("label", item["value"]),
                first_seen=item.get("first_seen"),
            )
        )
    return results


@app.post("/api/investigate", response_model=InvestigateResponse)
def investigate_indicator(payload: InvestigateRequest) -> InvestigateResponse:
    # To be wired to backend/engine/pivot_engine.py
    raise HTTPException(
        status_code=501,
        detail="Pivot Engine endpoint scaffolded. Connect backend/engine/pivot_engine.py to serve live investigations.",
    )


@app.post("/api/case-file", response_model=CaseFileResponse)
def generate_case_file(payload: CaseFileRequest) -> CaseFileResponse:
    # To be wired to backend/reports/case_summary.py & timeline_generator.py
    raise HTTPException(
        status_code=501,
        detail="Case File endpoint scaffolded. Connect backend/reports/* modules to serve live reports.",
    )
