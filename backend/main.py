"""Integrated FastAPI application connecting Pivot Engine (Part A), Case-File Generator (Part C), and React Frontend."""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from backend.engine import GraphInvestigationEngine, validate_investigation_result
from backend.engine.graph_builder import normalize_indicator_value
from backend.models.schemas import (
    CaseFileReport,
    CaseFileResponse,
    HealthResponse,
    IndicatorSuggestion,
    InvestigateRequest,
    SeedIndicatorType,
)
from backend.reports import (
    export_case_file_json,
    export_case_file_pdf,
    generate_case_file,
    to_ui_case_file_dict,
)
from backend.reports.router import cache_case_file, router as case_file_router

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
WORLD_PATH = DATA_DIR / "world.json"
RELATIONSHIPS_PATH = DATA_DIR / "relationships.json"

_TYPE_TO_API = {
    "ip": "ip_address",
    "upi": "upi_id",
    "certificate": "ssl_cert",
    "provider": "hosting_provider",
}

_API_TO_ENGINE_TYPE = {
    "domain": "domain",
    "upi_id": "upi",
    "upi": "upi",
    "phone": "phone",
    "phone_number": "phone",
}

_CONFIDENCE_TO_TITLE = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "very_low": "Very Low",
}

_CONFIDENCE_RANK = {"High": 4, "Medium": 3, "Low": 2, "Very Low": 1}

_DOMAIN_SYNTAX_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9-]+)+$")
_UPI_SYNTAX_RE = re.compile(r"^[a-z0-9._-]+@[a-z0-9.-]+\.[a-z0-9.-]+$")
_PHONE_SYNTAX_RE = re.compile(r"^\+?\d[\d-]{6,18}\d$")

app = FastAPI(
    title="Scam Intelligence & Investigation Platform API",
    version="1.0.0",
    description="Integrated Pivot Engine (Part A) and Automated Case File Generator (Part C).",
)

_DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]
_EXTRA_CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
_CORS_ORIGINS = _DEFAULT_CORS_ORIGINS + [
    origin for origin in _EXTRA_CORS_ORIGINS if origin not in _DEFAULT_CORS_ORIGINS
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cached runtime state (strictly isolated from evaluation ground-truth files)
_ENGINE: Optional[GraphInvestigationEngine] = None
_WORLD_RAW: List[dict] = []
_WORLD_BY_ID: Dict[str, dict] = {}
_RELS_RAW: List[dict] = []
_INVESTIGATION_CACHE: Dict[str, Any] = {}
_LOCAL_CASE_CACHE: Dict[str, CaseFileResponse] = {}


def _load_runtime_state(force_reload: bool = False) -> GraphInvestigationEngine:
    global _ENGINE, _WORLD_RAW, _WORLD_BY_ID, _RELS_RAW
    if _ENGINE is not None and not force_reload:
        return _ENGINE

    world_data = json.loads(WORLD_PATH.read_text(encoding="utf-8")) if WORLD_PATH.exists() else {}
    rel_data = (
        json.loads(RELATIONSHIPS_PATH.read_text(encoding="utf-8"))
        if RELATIONSHIPS_PATH.exists()
        else {}
    )
    _WORLD_RAW = list(world_data.get("indicators", []))
    _WORLD_BY_ID = {item["id"]: item for item in _WORLD_RAW if "id" in item}
    _RELS_RAW = list(rel_data.get("relationships", []))
    _ENGINE = GraphInvestigationEngine.from_files(
        world_path=WORLD_PATH,
        relationships_path=RELATIONSHIPS_PATH,
    )
    return _ENGINE


def _map_type_to_api(raw_type: str) -> str:
    return _TYPE_TO_API.get(raw_type, raw_type)


def _map_confidence_to_title(raw_conf: Any, score: float) -> str:
    if isinstance(raw_conf, str):
        mapped = _CONFIDENCE_TO_TITLE.get(raw_conf.strip().lower())
        if mapped:
            return mapped
    if score >= 0.80:
        return "High"
    if score >= 0.55:
        return "Medium"
    if score >= 0.25:
        return "Low"
    return "Very Low"


def _pick_higher_conf(a: str, b: str) -> str:
    return a if _CONFIDENCE_RANK.get(a, 0) >= _CONFIDENCE_RANK.get(b, 0) else b


def _clean_seed_input(raw_value: str) -> str:
    cleaned = raw_value.strip()
    cleaned = re.sub(r"^https?://", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split("/")[0].strip()


def _validate_seed_syntax(cleaned_value: str, explicit_type: Optional[str]) -> Optional[str]:
    if not cleaned_value:
        raise HTTPException(
            status_code=400,
            detail="Seed indicator cannot be empty. Provide a domain, UPI ID, or phone number.",
        )
    if any(ch.isspace() for ch in cleaned_value):
        raise HTTPException(
            status_code=400,
            detail="Invalid indicator format: whitespace is not allowed in domains, UPI IDs, or phone numbers.",
        )

    lowered = cleaned_value.lower()
    mapped_engine_type: Optional[str] = None
    if explicit_type:
        mapped_engine_type = _API_TO_ENGINE_TYPE.get(explicit_type.strip().lower())
        if not mapped_engine_type:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported seed indicator type '{explicit_type}'. Supported types: domain, upi_id, phone.",
            )

    if mapped_engine_type == "domain":
        if not _DOMAIN_SYNTAX_RE.match(lowered):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid domain format '{cleaned_value}'. Expected a domain such as echallan-pay-01.example.",
            )
    elif mapped_engine_type == "upi":
        if not _UPI_SYNTAX_RE.match(lowered):
            raise HTTPException(
                status_code=400,
                detail=f"Malformed UPI ID '{cleaned_value}'. Expected format such as handle@upi.example.",
            )
    elif mapped_engine_type == "phone":
        if not _PHONE_SYNTAX_RE.match(cleaned_value):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid phone number '{cleaned_value}'. Expected format such as +91-0000000101.",
            )
    else:
        # Auto-detect sanity checks so clearly malformed strings return 400 instead of 404
        if "@" in lowered:
            if not _UPI_SYNTAX_RE.match(lowered):
                raise HTTPException(
                    status_code=400,
                    detail=f"Malformed UPI ID '{cleaned_value}'. Expected format such as handle@upi.example.",
                )
        elif re.match(r"^\+?\d", cleaned_value) and "." not in cleaned_value:
            if not _PHONE_SYNTAX_RE.match(cleaned_value):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid phone number '{cleaned_value}'. Expected format such as +91-0000000101.",
                )
        else:
            if not _DOMAIN_SYNTAX_RE.match(lowered):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid indicator format '{cleaned_value}'. Enter a valid domain, UPI ID, or phone number.",
                )

    return mapped_engine_type


def _serialize_engine_result_for_ui(
    result: Any,
    elapsed_ms: float,
    include_weak_context: bool,
) -> Dict[str, Any]:
    seed_node = result.matched_nodes[0]
    seed_api_type = _map_type_to_api(seed_node.type)
    seed_dict = {
        "id": seed_node.id,
        "type": seed_api_type,
        "value": seed_node.value,
        "label": seed_node.value,
        "first_seen": seed_node.first_seen,
        "metadata": dict(seed_node.metadata),
    }

    discovered_map: Dict[str, dict] = {
        seed_node.id: {
            **seed_dict,
            "hop_distance": 0,
            "attribution_strength": "High",
            "is_contextual_only": False,
        }
    }

    for ent in result.discovered_entities:
        path = ent.investigation_path or []
        min_score = min((step.confidence_score for step in path), default=0.9)
        strength = _map_confidence_to_title(None, min_score)
        discovered_map[ent.id] = {
            "id": ent.id,
            "type": _map_type_to_api(ent.type),
            "value": ent.value,
            "label": ent.value,
            "first_seen": ent.first_seen,
            "metadata": dict(ent.metadata),
            "hop_distance": ent.traversal_depth,
            "attribution_strength": strength,
            "is_contextual_only": False,
        }

    relationships_out: List[dict] = []
    seen_rel_ids: set[str] = set()

    for rel in result.discovered_relationships:
        seen_rel_ids.add(rel.id)
        conf_title = _map_confidence_to_title(rel.confidence, rel.confidence_score)
        relationships_out.append(
            {
                "id": rel.id,
                "source_id": rel.source_id,
                "target_id": rel.target_id,
                "source_value": rel.source_value,
                "target_value": rel.target_value,
                "relationship_type": rel.type,
                "confidence_score": rel.confidence_score,
                "confidence_level": conf_title,
                "is_weak_context": False,
                "evidence": rel.evidence,
                "explanation": rel.explanation,
                "observed_at": rel.observed_at,
            }
        )

    if include_weak_context:
        for rej in result.rejected_relationships:
            if rej.id in seen_rel_ids:
                continue
            seen_rel_ids.add(rej.id)
            conf_title = _map_confidence_to_title(rej.confidence, rej.confidence_score)
            for nid, nval, ntype in (
                (rej.source_id, rej.source_value, rej.source_type),
                (rej.target_id, rej.target_value, rej.target_type),
            ):
                if nid not in discovered_map:
                    wrec = _WORLD_BY_ID.get(nid, {})
                    discovered_map[nid] = {
                        "id": nid,
                        "type": _map_type_to_api(wrec.get("type", ntype)),
                        "value": wrec.get("value", nval),
                        "label": wrec.get("value", nval),
                        "first_seen": wrec.get("first_seen"),
                        "metadata": dict(wrec.get("metadata") or {}),
                        "hop_distance": rej.traversal_depth,
                        "attribution_strength": conf_title,
                        "is_contextual_only": True,
                    }
            relationships_out.append(
                {
                    "id": rej.id,
                    "source_id": rej.source_id,
                    "target_id": rej.target_id,
                    "source_value": rej.source_value,
                    "target_value": rej.target_value,
                    "relationship_type": rej.type,
                    "confidence_score": rej.confidence_score,
                    "confidence_level": conf_title,
                    "is_weak_context": True,
                    "evidence": rej.evidence,
                    "explanation": rej.rejection_reason,
                    "observed_at": rej.observed_at,
                }
            )

    discovered_list = sorted(
        discovered_map.values(), key=lambda x: (x["hop_distance"], x["id"])
    )

    category_counts: Dict[str, int] = {}
    for item in discovered_list:
        category_counts[item["type"]] = category_counts.get(item["type"], 0) + 1

    strong_count = sum(1 for r in relationships_out if not r["is_weak_context"])
    weak_count = sum(1 for r in relationships_out if r["is_weak_context"])

    nodes = [
        {
            "id": ind["id"],
            "type": ind["type"],
            "value": ind["value"],
            "label": ind["label"],
            "is_seed": (ind["id"] == seed_node.id),
            "hop_distance": ind["hop_distance"],
            "attribution_strength": ind["attribution_strength"],
            "is_contextual_only": ind["is_contextual_only"],
            "first_seen": ind["first_seen"],
            "metadata": ind["metadata"],
        }
        for ind in discovered_list
    ]

    edges = [
        {
            "id": rel["id"],
            "source": rel["source_id"],
            "target": rel["target_id"],
            "relationship_type": rel["relationship_type"],
            "confidence_score": rel["confidence_score"],
            "confidence_level": rel["confidence_level"],
            "is_weak_context": rel["is_weak_context"],
            "evidence": rel["evidence"],
            "observed_at": rel["observed_at"],
        }
        for rel in relationships_out
    ]

    chains = [
        {
            "chain_id": f"CHAIN-{idx + 1:02d}",
            "summary": f"{rel['source_value']} <-> {rel['target_value']} ({rel['relationship_type'].replace('_', ' ')})",
            "confidence_level": rel["confidence_level"],
            "steps": [rel["explanation"]],
        }
        for idx, rel in enumerate([r for r in relationships_out if not r["is_weak_context"]][:12])
    ]

    investigation_id = f"INV-{seed_node.id}"
    return {
        "investigation_id": investigation_id,
        "investigated_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_ms": round(elapsed_ms, 2),
        "seed_indicator": seed_dict,
        "summary_stats": {
            "total_indicators": len(discovered_list),
            "total_relationships": len(relationships_out),
            "strong_connections": strong_count,
            "weak_connections": weak_count,
            "category_counts": category_counts,
        },
        "discovered_indicators": discovered_list,
        "relationships": relationships_out,
        "graph": {"nodes": nodes, "edges": edges},
        "connection_chains": chains,
        "warnings": list(result.warnings),
    }


@app.exception_handler(Exception)
async def _safe_unhandled_exception_handler(_, exc: Exception) -> JSONResponse:
    if isinstance(exc, HTTPException):
        raise exc
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal investigation processing error occurred."},
    )


@app.get("/api/health", response_model=HealthResponse)
@app.get("/api/v1/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    engine = _load_runtime_state()
    return HealthResponse(
        status="ok" if engine.inv_graph.node_count > 0 else "degraded",
        dataset_loaded=engine.inv_graph.node_count > 0,
        total_indicators=engine.inv_graph.node_count,
        total_relationships=engine.inv_graph.edge_count,
        supported_seed_types=[
            SeedIndicatorType.DOMAIN,
            SeedIndicatorType.UPI_ID,
            SeedIndicatorType.PHONE,
        ],
        engine_ready=True,
    )


@app.get("/api/indicators/suggestions", response_model=List[IndicatorSuggestion])
def list_indicator_suggestions(
    q: str = Query(default="", description="Optional substring filter"),
    type: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> List[IndicatorSuggestion]:
    _load_runtime_state()
    supported_raw_types = {"domain", "upi", "phone"}
    engine_type_filter = _API_TO_ENGINE_TYPE.get(type.lower()) if type else None
    query_lower = normalize_indicator_value(q)

    results: List[IndicatorSuggestion] = []
    for item in _WORLD_RAW:
        raw_type = item.get("type", "")
        if raw_type not in supported_raw_types:
            continue
        if engine_type_filter and raw_type != engine_type_filter:
            continue
        val = item.get("value", "")
        if query_lower and query_lower not in val.lower() and query_lower not in item.get("id", "").lower():
            continue
        results.append(
            IndicatorSuggestion(
                id=item["id"],
                type=_map_type_to_api(raw_type),
                value=val,
                label=val,
                first_seen=item.get("first_seen"),
            )
        )
        if len(results) >= limit:
            break
    return results


@app.get("/api/world/overview")
def get_world_overview() -> Dict[str, Any]:
    """Return indexed world indicators and relationships without ground-truth evaluation files."""
    _load_runtime_state()
    rel_counts: Dict[str, int] = {}
    strong_counts: Dict[str, int] = {}
    weak_types = {"hosted_on_ip", "hosted_by_provider", "uses_hosting_provider"}

    for rel in _RELS_RAW:
        src = rel.get("source") or rel.get("source_id")
        tgt = rel.get("target") or rel.get("target_id")
        rtype = rel.get("type") or rel.get("relationship_type")
        if src:
            rel_counts[src] = rel_counts.get(src, 0) + 1
            if rtype not in weak_types:
                strong_counts[src] = strong_counts.get(src, 0) + 1
        if tgt:
            rel_counts[tgt] = rel_counts.get(tgt, 0) + 1
            if rtype not in weak_types:
                strong_counts[tgt] = strong_counts.get(tgt, 0) + 1

    return {
        "dataset_version": "synthetic-world-v1",
        "total_indicators": len(_WORLD_RAW),
        "total_relationships": len(_RELS_RAW),
        "indicators": [
            {
                **ind,
                "type": _map_type_to_api(ind.get("type", "domain")),
                "label": ind.get("value", ""),
                "relationship_count": rel_counts.get(ind["id"], 0),
                "strong_relationship_count": strong_counts.get(ind["id"], 0),
            }
            for ind in _WORLD_RAW
        ],
    }


@app.post("/api/investigate")
@app.post("/api/v1/investigations/pivot")
def investigate_indicator(payload: InvestigateRequest) -> Dict[str, Any]:
    engine = _load_runtime_state()
    if engine.inv_graph.node_count == 0:
        raise HTTPException(status_code=503, detail="Synthetic dataset is empty or not loaded.")

    raw_input = payload.indicator if payload.indicator is not None else (payload.indicator_value or "")
    cleaned = _clean_seed_input(raw_input)
    engine_type_hint = _validate_seed_syntax(cleaned, payload.indicator_type)

    t0 = time.perf_counter()
    # Check if the indicator exists under a non-seedable type when type wasn't explicitly constrained
    if engine_type_hint is None:
        all_matches = engine.lookup(cleaned)
        if all_matches and all(m.type not in {"domain", "upi", "phone"} for m in all_matches):
            found_type = _map_type_to_api(all_matches[0].type)
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported seed indicator type '{found_type}'. Supported inputs: domain, upi_id, phone.",
            )

    result = engine.investigate(
        cleaned,
        algorithm=payload.algorithm,
        max_depth=payload.max_depth,
        indicator_type=engine_type_hint,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    if result.status == "empty_dataset":
        raise HTTPException(status_code=503, detail="Synthetic dataset is empty or not loaded.")
    if result.status == "not_found" or not result.matched_nodes:
        raise HTTPException(
            status_code=404,
            detail=f"Indicator '{cleaned}' was not found in the synthetic dataset.",
        )

    validation = validate_investigation_result(result, inv_graph=engine.inv_graph, strict_evidence=False)
    if not validation.is_valid:
        raise HTTPException(
            status_code=500,
            detail="Investigation result failed internal integrity validation.",
        )

    ui_payload = _serialize_engine_result_for_ui(
        result,
        elapsed_ms=elapsed_ms,
        include_weak_context=payload.include_weak_context,
    )
    _INVESTIGATION_CACHE[ui_payload["investigation_id"]] = {
        "engine_result": result,
        "ui_payload": ui_payload,
    }
    return ui_payload


@app.post("/api/case-file")
def build_ui_case_file(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    _load_runtime_state()
    inv_id = payload.get("investigation_id")
    inv_result_payload = payload.get("investigation_result")
    seed_indicator = payload.get("indicator")

    source_for_builder: Any = None
    if inv_id and inv_id in _INVESTIGATION_CACHE:
        source_for_builder = _INVESTIGATION_CACHE[inv_id]["engine_result"]
    elif inv_result_payload:
        source_for_builder = inv_result_payload
    elif seed_indicator:
        inv_data = investigate_indicator(InvestigateRequest(indicator=str(seed_indicator)))
        source_for_builder = _INVESTIGATION_CACHE[inv_data["investigation_id"]]["engine_result"]
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide investigation_id, investigation_result, or indicator to generate a case file.",
        )

    case_resp = generate_case_file(
        source_for_builder,
        case_id=f"CASE-{inv_id.replace('INV-', '')}" if inv_id else None,
        investigator_note=payload.get("investigator_note"),
        world_lookup=_WORLD_BY_ID,
    )
    cache_case_file(case_resp)
    _LOCAL_CASE_CACHE[case_resp.case_id] = case_resp
    return to_ui_case_file_dict(case_resp)


def _resolve_case_response(case_payload: Dict[str, Any]) -> CaseFileResponse | CaseFileReport:
    if "investigation_overview" in case_payload and "executive_summary" in case_payload:
        return CaseFileReport.model_validate(case_payload)

    overview = case_payload.get("overview") or {}
    case_id = overview.get("case_id") or case_payload.get("case_id")
    if case_id and case_id in _LOCAL_CASE_CACHE:
        return _LOCAL_CASE_CACHE[case_id]

    inv_id = overview.get("investigation_id") or case_payload.get("investigation_id")
    if inv_id and inv_id in _INVESTIGATION_CACHE:
        case_resp = generate_case_file(
            _INVESTIGATION_CACHE[inv_id]["engine_result"],
            case_id=case_id,
            world_lookup=_WORLD_BY_ID,
        )
        cache_case_file(case_resp)
        _LOCAL_CASE_CACHE[case_resp.case_id] = case_resp
        return case_resp

    seed_val = overview.get("seed_indicator")
    if seed_val:
        inv_data = investigate_indicator(InvestigateRequest(indicator=str(seed_val)))
        case_resp = generate_case_file(
            _INVESTIGATION_CACHE[inv_data["investigation_id"]]["engine_result"],
            case_id=case_id,
            world_lookup=_WORLD_BY_ID,
        )
        cache_case_file(case_resp)
        _LOCAL_CASE_CACHE[case_resp.case_id] = case_resp
        return case_resp

    raise HTTPException(status_code=400, detail="Unable to resolve Case File data for export.")


@app.post("/api/case-file/export/json")
def export_posted_case_json(case_payload: Dict[str, Any] = Body(...)) -> Response:
    case_resp = _resolve_case_response(case_payload)
    case_id = (
        case_resp.investigation_overview.case_id
        if isinstance(case_resp, CaseFileReport)
        else case_resp.case_id
    )
    json_text = export_case_file_json(case_resp)
    return Response(
        content=json_text,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.json"'},
    )


@app.post("/api/case-file/export/pdf")
def export_posted_case_pdf_integrated(case_payload: Dict[str, Any] = Body(...)) -> Response:
    case_resp = _resolve_case_response(case_payload)
    case_id = (
        case_resp.investigation_overview.case_id
        if isinstance(case_resp, CaseFileReport)
        else case_resp.case_id
    )
    pdf_bytes = export_case_file_pdf(case_resp)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.pdf"'},
    )


app.include_router(case_file_router)

_FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if (
    os.getenv("SERVE_FRONTEND", "").strip().lower() in ("1", "true", "yes")
    and _FRONTEND_DIST.is_dir()
):
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="frontend")
