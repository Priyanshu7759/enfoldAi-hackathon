"""Orchestrator assembling a unified CaseFileResponse from Pivot Engine results.

Generates all 8 required sections (A-H) once so JSON and PDF exports stay
100% consistent and never re-run the Pivot Engine unnecessarily.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from backend.models.schemas import CaseFileReport, CaseFileResponse, InvestigationResponse
from backend.reports.case_summary import (
    build_evidence_table,
    build_executive_summary,
    build_investigation_graph_section,
    build_investigation_overview,
    build_limitations_and_confidence,
    build_recommended_actions,
    build_relationship_analysis,
    normalize_investigation_input,
)
from backend.reports.timeline_generator import build_timeline


def generate_case_file(
    raw_investigation: InvestigationResponse | Mapping[str, Any] | Any,
    *,
    case_id: Optional[str] = None,
    investigator_note: Optional[str] = None,
    world_lookup: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> CaseFileResponse:
    """Build a complete, evidence-backed CaseFileResponse from Pivot Engine output."""
    bundle = normalize_investigation_input(raw_investigation, world_lookup=world_lookup)
    now = datetime.now(timezone.utc)
    resolved_case_id = case_id or f"CASE-{now.strftime('%Y%m%d-%H%M%S')}"

    timeline = build_timeline(bundle.indicators, bundle.relationships)

    report = CaseFileReport(
        executive_summary=build_executive_summary(bundle),
        investigation_overview=build_investigation_overview(
            bundle,
            case_id=resolved_case_id,
            generated_at=now,
            investigator_note=investigator_note,
        ),
        evidence_table=build_evidence_table(bundle),
        relationship_analysis=build_relationship_analysis(bundle),
        investigation_graph=build_investigation_graph_section(bundle),
        timeline=timeline,
        recommended_actions=build_recommended_actions(bundle),
        limitations_and_confidence=build_limitations_and_confidence(bundle, timeline),
    )

    return CaseFileResponse(
        case_id=resolved_case_id,
        investigation_id=bundle.investigation_id,
        generated_at=now,
        export_urls={
            "json": f"/api/case-file/{resolved_case_id}/export/json",
            "pdf": f"/api/case-file/{resolved_case_id}/export/pdf",
        },
        case_file=report,
    )
