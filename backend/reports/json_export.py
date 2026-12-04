"""Structured JSON evidence package exporter and UI adapter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Union

from backend.models.schemas import CaseFileReport, CaseFileResponse
from backend.reports.timeline_generator import MISSING_DATE_LABEL


def unwrap_case_file_report(payload: Union[CaseFileResponse, CaseFileReport]) -> CaseFileReport:
    """Extract CaseFileReport from either CaseFileResponse or CaseFileReport."""
    return payload.case_file if isinstance(payload, CaseFileResponse) else payload


def export_case_file_json(
    payload: Union[CaseFileResponse, CaseFileReport],
    output_path: Optional[Union[str, Path]] = None,
) -> str:
    """Serialize CaseFileReport to deterministic JSON (consistent 1:1 with PDF export)."""
    report = unwrap_case_file_report(payload)
    json_text = report.model_dump_json(indent=2)
    if output_path is not None:
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json_text, encoding="utf-8")
    return json_text


def to_ui_case_file_dict(payload: Union[CaseFileResponse, CaseFileReport]) -> Dict[str, Any]:
    """Convert CaseFileReport into the flat section dictionary consumed by CaseFilePage.jsx."""
    report = unwrap_case_file_report(payload)
    ov = report.investigation_overview
    ind_map = {n.id: n.label for n in report.investigation_graph.graph.nodes}

    return {
        "overview": {
            "case_id": ov.case_id,
            "investigation_id": ov.investigation_id,
            "seed_indicator": ov.seed_indicator,
            "seed_category": ov.seed_category.value,
            "generated_at": ov.investigation_datetime.isoformat(),
            "total_discovered_indicators": ov.total_discovered_indicators,
            "total_discovered_relationships": ov.total_discovered_relationships,
            "infrastructure_categories": sorted(ov.infrastructure_categories.keys()),
            "overall_confidence": ov.overall_confidence.value,
        },
        "executive_summary": " ".join(
            part
            for part in (
                report.executive_summary.plain_language_summary,
                report.executive_summary.overall_assessment,
                report.executive_summary.key_limitation_note,
            )
            if part
        ),
        "evidence_table": [
            {
                "indicator_id": row.indicator_id,
                "indicator_value": row.indicator_value,
                "indicator_type": row.category.value,
                "relationship_summary": row.relationship_type.value.replace("_", " "),
                "supporting_evidence": row.evidence_summary,
                "confidence_level": row.confidence_level.value,
                "confidence_score": row.confidence_score,
                "is_weak_context": row.is_weak_context,
            }
            for row in report.evidence_table
        ],
        "relationship_analysis": [
            f"[{step.confidence_level.value}] {step.from_indicator} -> {step.to_indicator}: {step.plain_language_explanation}"
            for step in report.relationship_analysis.pivot_chains
        ]
        + [report.relationship_analysis.weak_contextual_links_summary],
        "graph_snapshot": json.loads(report.investigation_graph.graph.model_dump_json()),
        "timeline": [
            {
                "date": evt.event_date or MISSING_DATE_LABEL,
                "indicator_id": evt.indicator_id,
                "indicator_value": evt.indicator_value,
                "event_description": evt.event_description,
                "source_record_id": evt.supporting_record_id,
            }
            for evt in report.timeline
        ],
        "recommended_actions": [
            {
                "action_id": act.action_id,
                "title": act.finding_basis,
                "recipient": act.suggested_recipient,
                "rationale": act.recommended_action,
                "supporting_indicators": [
                    ind_map.get(iid, iid) for iid in act.supporting_indicator_ids
                ],
                "priority": act.priority,
            }
            for act in report.recommended_actions
        ],
        "limitations_and_confidence": {
            "strong_evidence_summary": [report.limitations_and_confidence.strong_evidence_summary],
            "weak_evidence_summary": [report.limitations_and_confidence.weak_evidence_summary],
            "unverified_items": report.limitations_and_confidence.unverified_information,
            "cannot_conclude": report.limitations_and_confidence.non_attributable_conclusions,
        },
    }
