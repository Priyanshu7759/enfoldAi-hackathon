"""FastAPI router for Case File generation and PDF/JSON exports (Part C)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import Response

from backend.models.schemas import CaseFileGenerateRequest, CaseFileReport, CaseFileResponse
from backend.reports.case_file_builder import generate_case_file
from backend.reports.json_export import export_case_file_json
from backend.reports.pdf_generator import export_case_file_pdf

router = APIRouter(tags=["case-file"])

# In-memory cache of generated Case Files so JSON/PDF exports do not re-run investigation.
_CASE_CACHE: Dict[str, CaseFileResponse] = {}


def cache_case_file(case_resp: CaseFileResponse) -> CaseFileResponse:
    _CASE_CACHE[case_resp.case_id] = case_resp
    return case_resp


@router.post("/api/case-file/generate", response_model=CaseFileResponse)
def generate_case_file_from_payload(
    investigation_payload: Dict[str, Any] = Body(...),
    investigator_note: str | None = None,
) -> CaseFileResponse:
    """Generate and cache a structured Case File from Pivot Engine output."""
    if not investigation_payload:
        raise HTTPException(status_code=400, detail="Investigation payload is required.")
    case_resp = generate_case_file(
        investigation_payload,
        investigator_note=investigator_note,
    )
    return cache_case_file(case_resp)


@router.get("/api/case-file/{case_id}/export/json")
@router.get("/api/v1/reports/{case_id}/export/json")
def download_case_json(case_id: str) -> Response:
    """Download structured JSON evidence package for a generated case_id."""
    cached = _CASE_CACHE.get(case_id)
    if not cached:
        raise HTTPException(status_code=404, detail=f"Case file '{case_id}' not found.")
    json_text = export_case_file_json(cached)
    return Response(
        content=json_text,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.json"'},
    )


@router.get("/api/case-file/{case_id}/export/pdf")
@router.get("/api/v1/reports/{case_id}/export/pdf")
def download_case_pdf(case_id: str) -> Response:
    """Download formatted PDF case file for a generated case_id."""
    cached = _CASE_CACHE.get(case_id)
    if not cached:
        raise HTTPException(status_code=404, detail=f"Case file '{case_id}' not found.")
    pdf_bytes = export_case_file_pdf(cached)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.pdf"'},
    )


@router.post("/api/case-file/export/pdf")
def export_posted_case_pdf(report: CaseFileReport) -> Response:
    """Render and download a PDF directly from a posted CaseFileReport payload."""
    pdf_bytes = export_case_file_pdf(report)
    case_id = report.investigation_overview.case_id
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.pdf"'},
    )
