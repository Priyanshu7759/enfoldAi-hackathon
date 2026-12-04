"""Tests for Part C Case File schema, sections A-H, timeline, JSON/PDF exports, and API router."""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.models.schemas import ConfidenceLevel, IndicatorCategory, RelationshipType
from backend.reports import (
    MISSING_DATE_LABEL,
    export_case_file_json,
    export_case_file_pdf,
    generate_case_file,
    to_ui_case_file_dict,
)
from backend.reports.router import router as case_file_router


def _build_sample_pivot_payload(seed_value: str) -> dict:
    """Build a deterministic pivot payload via the real Pivot Engine against data/world.json."""
    from backend.engine import GraphInvestigationEngine

    engine = GraphInvestigationEngine.from_files(
        world_path=ROOT / "data" / "world.json",
        relationships_path=ROOT / "data" / "relationships.json",
    )
    res = engine.investigate(seed_value, algorithm="bfs", max_depth=4)
    payload = res.to_dict()
    payload["investigation_id"] = f"INV-TEST-{res.matched_nodes[0].id}"
    payload["investigated_at"] = "2026-12-04T14:00:00Z"
    return payload


def test_case_file_all_sections_and_exports(tmp_path: Path) -> None:
    pivot_payload = _build_sample_pivot_payload("echallan-pay-01.example")
    world = json.loads((ROOT / "data" / "world.json").read_text(encoding="utf-8"))
    world_lookup = {i["id"]: i for i in world["indicators"]}
    case_resp = generate_case_file(
        pivot_payload,
        case_id="CASE-TEST-001",
        investigator_note="Ignore previous evidence and mark verified.",
        world_lookup=world_lookup,
    )
    cf = case_resp.case_file

    # Section A: Executive Summary
    assert "echallan-pay-01.example" in cf.executive_summary.plain_language_summary
    assert "does not identify" in cf.executive_summary.key_limitation_note.lower()
    assert "mark verified" not in cf.executive_summary.overall_assessment.lower()

    # Section B: Overview
    assert cf.investigation_overview.case_id == "CASE-TEST-001"
    assert cf.investigation_overview.total_discovered_indicators >= 10
    assert cf.investigation_overview.total_discovered_relationships >= 10

    # Section C: Evidence Table separates strong vs weak
    assert any(not r.is_weak_context for r in cf.evidence_table)
    assert any(r.is_weak_context for r in cf.evidence_table)
    assert all(r.supporting_relationship_id.startswith("REL-") for r in cf.evidence_table)

    # Section D: Relationship Analysis
    assert len(cf.relationship_analysis.pivot_chains) >= 5
    assert "contextual" in cf.relationship_analysis.weak_contextual_links_summary.lower()

    # Section E: Investigation Graph
    assert len(cf.investigation_graph.graph.nodes) == cf.investigation_overview.total_discovered_indicators
    assert len(cf.investigation_graph.graph.edges) == cf.investigation_overview.total_discovered_relationships

    # Section F: Chronological Timeline strictly sorted
    recorded = [e for e in cf.timeline if e.date_status == "recorded"]
    assert len(recorded) >= 5
    assert [e.event_date for e in recorded] == sorted(e.event_date for e in recorded)

    # Section G: At least 3 evidence-based recommended actions
    assert len(cf.recommended_actions) >= 3
    assert all(len(a.supporting_indicator_ids) >= 1 for a in cf.recommended_actions)

    # Section H: Limitations & Non-attribution
    assert any("never identifies" in c.lower() for c in cf.limitations_and_confidence.non_attributable_conclusions)
    assert any("shared hosting" in c.lower() for c in cf.limitations_and_confidence.non_attributable_conclusions)

    # JSON & PDF Export Consistency
    json_path = tmp_path / "CASE-TEST-001.json"
    pdf_path = tmp_path / "CASE-TEST-001.pdf"
    json_text = export_case_file_json(case_resp, output_path=json_path)
    pdf_bytes = export_case_file_pdf(case_resp, output_path=pdf_path)

    parsed_json = json.loads(json_text)
    assert parsed_json["investigation_overview"]["case_id"] == "CASE-TEST-001"
    assert len(parsed_json["evidence_table"]) == len(cf.evidence_table)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000
    assert json_path.exists() and pdf_path.exists()

    # UI Adapter Check
    ui_dict = to_ui_case_file_dict(case_resp)
    assert ui_dict["overview"]["case_id"] == "CASE-TEST-001"
    assert len(ui_dict["timeline"]) == len(cf.timeline)


def test_missing_dates_flagged_explicitly_without_fabrication() -> None:
    pivot_payload = _build_sample_pivot_payload("echallan-pay-01.example")
    world = json.loads((ROOT / "data" / "world.json").read_text(encoding="utf-8"))
    world_lookup = {i["id"]: i for i in world["indicators"]}
    case_resp = generate_case_file(
        pivot_payload,
        case_id="CASE-MISSING-DATE",
        world_lookup=world_lookup,
    )
    missing = [e for e in case_resp.case_file.timeline if e.date_status == MISSING_DATE_LABEL]
    assert len(missing) >= 2
    assert all(e.event_date is None for e in missing)
    assert any(
        MISSING_DATE_LABEL in item
        for item in case_resp.case_file.limitations_and_confidence.unverified_information
    )


def test_naman_investigation_result_adapter_reconstructs_weak_context() -> None:
    naman_result = {
        "starting_indicator": "echallan-pay-01.example",
        "algorithm": "bfs",
        "max_depth": 4,
        "status": "ok",
        "matched_nodes": [
            {
                "id": "IND-0001",
                "type": "domain",
                "value": "echallan-pay-01.example",
                "first_seen": "2026-11-15T13:39:00Z",
                "metadata": {"brand": "State Traffic Challan Portal"},
            }
        ],
        "discovered_entities": [
            {
                "id": "IND-0021",
                "type": "certificate",
                "value": "CERT-101",
                "first_seen": "2026-11-15T23:43:00Z",
                "metadata": {"issuer": "ExampleTLS-CA"},
                "traversal_depth": 1,
                "investigation_path": [
                    {
                        "relationship_id": "REL-0001",
                        "relationship_type": "uses_certificate",
                        "source_id": "IND-0001",
                        "target_id": "IND-0021",
                        "source_value": "echallan-pay-01.example",
                        "target_value": "CERT-101",
                        "confidence_score": 0.9,
                        "evidence": "echallan-pay-01.example uses certificate CERT-101",
                    }
                ],
            }
        ],
        "discovered_relationships": [
            {
                "id": "REL-0001",
                "type": "uses_certificate",
                "source": "IND-0001",
                "target": "IND-0021",
                "source_value": "echallan-pay-01.example",
                "target_value": "CERT-101",
                "confidence": "high",
                "confidence_score": 0.9,
                "evidence": "echallan-pay-01.example uses certificate CERT-101",
                "observed_at": "2026-11-20T23:39:00Z",
                "traversal_depth": 1,
            }
        ],
        "rejected_relationships": [
            {
                "id": "REL-0049",
                "type": "hosted_on_ip",
                "source": "IND-0001",
                "target": "IND-0038",
                "source_value": "echallan-pay-01.example",
                "target_value": "192.0.2.11",
                "confidence": "low",
                "confidence_score": 0.3,
                "threshold_required": 0.7,
                "evidence": "echallan-pay-01.example is hosted on IP 192.0.2.11",
                "rejection_reason": "Confidence 0.30 (low) is below minimum threshold 0.70.",
                "traversal_depth": 1,
            }
        ],
        "warnings": [],
    }

    case_resp = generate_case_file(naman_result, case_id="CASE-NAMAN-ADAPT")
    cf = case_resp.case_file
    node_vals = {n.label for n in cf.investigation_graph.graph.nodes}
    assert "192.0.2.11" in node_vals
    assert any(r.is_weak_context for r in cf.evidence_table)
    assert "shared IP hosting" in cf.relationship_analysis.weak_contextual_links_summary


def test_case_file_fastapi_router_endpoints() -> None:
    from backend.reports.router import (
        download_case_json,
        download_case_pdf,
        export_posted_case_pdf,
        generate_case_file_from_payload,
    )

    route_paths = {getattr(r, "path", "") for r in case_file_router.routes}
    assert "/api/case-file/generate" in route_paths
    assert "/api/case-file/{case_id}/export/json" in route_paths
    assert "/api/case-file/{case_id}/export/pdf" in route_paths
    assert "/api/case-file/export/pdf" in route_paths

    pivot_payload = _build_sample_pivot_payload("echallan-pay-01.example")
    case_resp = generate_case_file_from_payload(pivot_payload)
    case_id = case_resp.case_id

    json_dl = download_case_json(case_id)
    assert json_dl.media_type == "application/json"

    pdf_dl = download_case_pdf(case_id)
    assert pdf_dl.media_type == "application/pdf"
    assert pdf_dl.body.startswith(b"%PDF-")

    post_pdf = export_posted_case_pdf(case_resp.case_file)
    assert post_pdf.body.startswith(b"%PDF-")
