"""Focused unit tests for the NetworkX Graph-Based Relationship Investigation Engine."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

import networkx as nx
import pytest

from backend.engine import (
    ConfidencePolicy,
    GraphInvestigationEngine,
    build_graph,
    build_graph_from_files,
    investigate_bfs,
    investigate_dfs,
    load_dataset,
    lookup_indicator,
    validate_investigation_result,
)


def _sample_records() -> tuple[list[dict], list[dict]]:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "seed.example", "first_seen": "2026-11-16T00:00:00Z", "metadata": {"brand": "Test"}},
        {"id": "IND-2", "type": "certificate", "value": "CERT-101", "first_seen": "2026-11-16T00:00:00Z", "metadata": {}},
        {"id": "IND-3", "type": "domain", "value": "linked.example", "first_seen": "2026-11-17T00:00:00Z", "metadata": {}},
        {"id": "IND-4", "type": "ip", "value": "192.0.2.10", "first_seen": "2026-11-15T00:00:00Z", "metadata": {}},
        {"id": "IND-5", "type": "domain", "value": "legit-cohosted.example", "first_seen": "2026-11-15T00:00:00Z", "metadata": {}},
        {"id": "IND-6", "type": "email", "value": "help@seed.example", "first_seen": "2026-11-18T00:00:00Z", "metadata": {}},
        {"id": "IND-7", "type": "upi", "value": "pay01@upi.example", "first_seen": "2026-11-18T00:00:00Z", "metadata": {}},
        {"id": "IND-8", "type": "domain", "value": "hidden-behind-weak-upi.example", "first_seen": "2026-11-19T00:00:00Z", "metadata": {}},
    ]
    relationships = [
        {
            "id": "REL-1",
            "source": "IND-1",
            "target": "IND-2",
            "type": "uses_certificate",
            "confidence": "high",
            "evidence": "seed.example uses certificate CERT-101",
            "observed_at": "2026-11-16T01:00:00Z",
        },
        {
            "id": "REL-2",
            "source": "IND-3",
            "target": "IND-2",
            "type": "uses_certificate",
            "confidence": "high",
            "evidence": "linked.example uses certificate CERT-101",
            "observed_at": "2026-11-17T01:00:00Z",
        },
        {
            "id": "REL-3",
            "source": "IND-1",
            "target": "IND-4",
            "type": "hosted_on_ip",
            "confidence": "low",
            "evidence": "seed.example is hosted on IP 192.0.2.10",
            "observed_at": "2026-11-16T00:30:00Z",
        },
        {
            "id": "REL-4",
            "source": "IND-5",
            "target": "IND-4",
            "type": "hosted_on_ip",
            "confidence": "low",
            "evidence": "legit-cohosted.example is hosted on IP 192.0.2.10",
            "observed_at": "2026-11-15T01:00:00Z",
        },
        {
            "id": "REL-5",
            "source": "IND-1",
            "target": "IND-6",
            "type": "references_email",
            "confidence": "medium",
            "evidence": "seed.example references contact email help@seed.example",
            "observed_at": "2026-11-18T01:00:00Z",
        },
        {
            "id": "REL-6",
            "source": "IND-1",
            "target": "IND-7",
            "type": "references_upi",
            "confidence": "medium",  # Below references_upi threshold (0.85)
            "evidence": "seed.example references UPI pay01@upi.example",
            "observed_at": "2026-11-18T02:00:00Z",
        },
        {
            "id": "REL-7",
            "source": "IND-8",
            "target": "IND-7",
            "type": "references_upi",
            "confidence": "high",
            "evidence": "hidden-behind-weak-upi.example references UPI pay01@upi.example",
            "observed_at": "2026-11-19T02:00:00Z",
        },
    ]
    return indicators, relationships


def test_graph_construction_and_parallel_edges() -> None:
    indicators, relationships = _sample_records()
    # Add a second parallel relationship between IND-1 and IND-2
    relationships.append(
        {
            "id": "REL-PARALLEL",
            "source": "IND-1",
            "target": "IND-2",
            "type": "uses_certificate",
            "confidence": 0.95,
            "evidence": "Secondary TLS handshake observation for CERT-101",
            "observed_at": "2026-11-18T00:00:00Z",
        }
    )

    inv_graph = build_graph(indicators, relationships)
    assert isinstance(inv_graph.graph, nx.MultiDiGraph)
    assert inv_graph.node_count == 8
    assert inv_graph.edge_count == 8
    assert inv_graph.graph.number_of_edges("IND-1", "IND-2") == 2
    assert inv_graph.graph.nodes["IND-1"]["value"] == "seed.example"
    assert inv_graph.graph.edges["IND-1", "IND-2", "REL-1"]["evidence"] == (
        "seed.example uses certificate CERT-101"
    )


def test_indicator_lookup_normalization_and_multiple_matches() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "EchoTest.example", "first_seen": None, "metadata": {}},
        {"id": "IND-2", "type": "certificate", "value": "CERT-101", "first_seen": None, "metadata": {}},
        {"id": "IND-3", "type": "tracking_id", "value": "cert-101", "first_seen": None, "metadata": {}},
    ]
    inv_graph = build_graph(indicators, [])

    domain_matches = lookup_indicator(inv_graph, "  echotest.example ")
    assert len(domain_matches) == 1
    assert domain_matches[0].id == "IND-1"

    multi_matches = lookup_indicator(inv_graph, "CERT-101")
    assert [m.id for m in multi_matches] == ["IND-2", "IND-3"]

    typed_match = lookup_indicator(inv_graph, "CERT-101", indicator_type="certificate")
    assert [m.id for m in typed_match] == ["IND-2"]

    assert lookup_indicator(inv_graph, "nonexistent.example") == []
    assert lookup_indicator(inv_graph, "   ") == []


def test_bfs_and_dfs_traversal_and_thresholds() -> None:
    indicators, relationships = _sample_records()
    inv_graph = build_graph(indicators, relationships)

    bfs_res = investigate_bfs(inv_graph, "seed.example", max_depth=3)
    dfs_res = investigate_dfs(inv_graph, "seed.example", max_depth=3)

    assert bfs_res.status == "ok"
    assert dfs_res.status == "ok"

    # Expected qualifying discoveries: IND-2 (CERT-101), IND-3 (linked.example), IND-6 (help@seed.example)
    # Weak IP (IND-4) and cohosted legit (IND-5) must NOT be expanded; weak UPI (IND-7/IND-8) must NOT expand.
    expected_ids = {"IND-2", "IND-3", "IND-6"}
    assert {e.id for e in bfs_res.discovered_entities} == expected_ids
    assert {e.id for e in dfs_res.discovered_entities} == expected_ids

    # references_email (medium=0.70 >= 0.65) qualified, while references_upi (medium=0.70 < 0.85) was rejected
    qualifying_rel_ids = {r.id for r in bfs_res.discovered_relationships}
    rejected_rel_ids = {r.id for r in bfs_res.rejected_relationships}
    assert qualifying_rel_ids == {"REL-1", "REL-2", "REL-5"}
    assert rejected_rel_ids == {"REL-3", "REL-6"}

    # Check depth & investigation path for IND-3 (seed.example -> CERT-101 -> linked.example)
    linked = next(e for e in bfs_res.discovered_entities if e.id == "IND-3")
    assert linked.traversal_depth == 2
    assert [step.relationship_id for step in linked.investigation_path] == ["REL-1", "REL-2"]


def test_missing_or_invalid_confidence_never_treated_as_high() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "a.example", "first_seen": None, "metadata": {}},
        {"id": "IND-2", "type": "certificate", "value": "CERT-1", "first_seen": None, "metadata": {}},
        {"id": "IND-3", "type": "certificate", "value": "CERT-2", "first_seen": None, "metadata": {}},
        {"id": "IND-4", "type": "certificate", "value": "CERT-3", "first_seen": None, "metadata": {}},
    ]
    relationships = [
        {"id": "REL-NONE", "source": "IND-1", "target": "IND-2", "type": "uses_certificate", "confidence": None, "evidence": "missing"},
        {"id": "REL-BAD", "source": "IND-1", "target": "IND-3", "type": "uses_certificate", "confidence": "invalid_tier", "evidence": "bad"},
        {"id": "REL-BOOL", "source": "IND-1", "target": "IND-4", "type": "uses_certificate", "confidence": True, "evidence": "bool"},
    ]
    inv_graph = build_graph(indicators, relationships)
    res = investigate_bfs(inv_graph, "a.example", max_depth=2)

    assert res.discovered_entities == []
    assert res.discovered_relationships == []
    assert {r.id for r in res.rejected_relationships} == {"REL-NONE", "REL-BAD", "REL-BOOL"}
    assert all(r.confidence_score == 0.0 for r in res.rejected_relationships)


def test_cycles_and_depth_limits_terminate_safely() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "d1.example"},
        {"id": "IND-2", "type": "certificate", "value": "CERT-1"},
        {"id": "IND-3", "type": "domain", "value": "d2.example"},
        {"id": "IND-4", "type": "tracking_id", "value": "TRACK-1"},
    ]
    relationships = [
        {"id": "REL-1", "source": "IND-1", "target": "IND-2", "type": "uses_certificate", "confidence": "high", "evidence": "e1"},
        {"id": "REL-2", "source": "IND-3", "target": "IND-2", "type": "uses_certificate", "confidence": "high", "evidence": "e2"},
        {"id": "REL-3", "source": "IND-3", "target": "IND-4", "type": "contains_tracking_id", "confidence": "high", "evidence": "e3"},
        {"id": "REL-4", "source": "IND-1", "target": "IND-4", "type": "contains_tracking_id", "confidence": "high", "evidence": "e4"},
    ]
    inv_graph = build_graph(indicators, relationships)

    for algo in ("bfs", "dfs"):
        res = (investigate_bfs if algo == "bfs" else investigate_dfs)(inv_graph, "d1.example", max_depth=5)
        assert len(res.discovered_entities) == 3
        assert len({e.id for e in res.discovered_entities}) == 3
        assert len(res.discovered_relationships) == 4

    depth_1 = investigate_bfs(inv_graph, "d1.example", max_depth=1)
    assert {e.id for e in depth_1.discovered_entities} == {"IND-2", "IND-4"}
    assert "IND-3" not in {e.id for e in depth_1.discovered_entities}


def test_real_synthetic_dataset_decoy_suppression_and_serialization() -> None:
    engine = GraphInvestigationEngine.from_files()
    assert engine.inv_graph.node_count == 432
    assert engine.inv_graph.edge_count == 571

    # echallan-pay-01.example shares IP 192.0.2.11 with 4 legitimate Decoy 1 domains
    # (localbakery.example, citybookshop.example, greenvalleyclinic.example, sunrisecafe.example)
    result = engine.investigate("echallan-pay-01.example", algorithm="bfs", max_depth=4)
    assert result.status == "ok"
    discovered_values = {e.value for e in result.discovered_entities}
    for legit_decoy in (
        "localbakery.example",
        "citybookshop.example",
        "greenvalleyclinic.example",
        "sunrisecafe.example",
        "192.0.2.11",
        "PROV-BHARATCLOUD",
    ):
        assert legit_decoy not in discovered_values

    # Check rejected relationships contain low-confidence IP/provider links
    assert any(r.type == "hosted_on_ip" for r in result.rejected_relationships)

    # Ensure serialized dict exposes zero NetworkX objects and preserves evidence
    payload = result.to_dict()
    assert json.dumps(payload)  # Must be cleanly JSON-serializable
    assert payload["starting_indicator"] == "echallan-pay-01.example"
    assert len(payload["matched_nodes"]) == 1
    assert all(rel["evidence"] and rel["confidence_score"] >= 0.65 for rel in payload["discovered_relationships"])


def test_empty_dataset_unknown_indicator_and_malformed_records(tmp_path: Path) -> None:
    world_file = tmp_path / "world.json"
    rel_file = tmp_path / "relationships.json"
    world_file.write_text(json.dumps({"indicators": [{"id": "BAD"}]}), encoding="utf-8")
    rel_file.write_text("{not valid json", encoding="utf-8")

    indicators, relationships, warnings = load_dataset(world_file, rel_file)
    assert indicators == []
    assert relationships == []
    assert len(warnings) >= 2

    empty_graph = build_graph(indicators, relationships, initial_warnings=warnings)
    res_empty = investigate_bfs(empty_graph, "anything.example")
    assert res_empty.status == "empty_dataset"
    assert res_empty.discovered_entities == []

    # Missing indicator on populated graph
    populated = build_graph_from_files()
    res_missing = investigate_bfs(populated, "does-not-exist.example")
    assert res_missing.status == "not_found"
    assert res_missing.matched_nodes == []
    assert res_missing.discovered_entities == []


def test_custom_confidence_policy_overrides() -> None:
    indicators, relationships = _sample_records()
    inv_graph = build_graph(indicators, relationships)

    strict_policy = ConfidencePolicy(thresholds={"uses_certificate": 0.95, "references_email": 0.80})
    res = investigate_bfs(inv_graph, "seed.example", confidence_policy=strict_policy)
    assert res.discovered_entities == []
    assert len(res.rejected_relationships) == 4


def test_repeated_executions_are_byte_identical_and_validated() -> None:
    engine = GraphInvestigationEngine.from_files()
    runs_bfs = [
        json.dumps(engine.investigate("echallan-pay-01.example", algorithm="bfs", max_depth=3).to_dict(), sort_keys=True)
        for _ in range(3)
    ]
    runs_dfs = [
        json.dumps(engine.investigate("echallan-pay-01.example", algorithm="dfs", max_depth=3).to_dict(), sort_keys=True)
        for _ in range(3)
    ]
    assert len(set(runs_bfs)) == 1
    assert len(set(runs_dfs)) == 1

    res = engine.investigate("echallan-pay-01.example", algorithm="bfs", max_depth=3)
    report = validate_investigation_result(res, inv_graph=engine.inv_graph, strict_evidence=True)
    assert report.is_valid, f"Validation errors: {report.errors}"
    assert report.errors == []


def test_duplicate_relationships_merge_evidence_without_confidence_inflation() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "dup-seed.example"},
        {"id": "IND-2", "type": "certificate", "value": "CERT-777"},
    ]
    relationships = [
        {
            "id": "REL-A",
            "source": "IND-1",
            "target": "IND-2",
            "type": "uses_certificate",
            "confidence": 0.88,
            "evidence": {
                "summary": "dup-seed.example serves CERT-777 in morning scan",
                "observation_source": "tls_scanner_1",
                "artifact_ref": "scan/01.json",
            },
            "observed_at": "2026-11-18T08:00:00Z",
        },
        {
            "id": "REL-B",
            "source": "IND-1",
            "target": "IND-2",
            "type": "uses_certificate",
            "confidence": 0.88,
            "evidence": {
                "summary": "dup-seed.example serves CERT-777 in evening scan",
                "observation_source": "tls_scanner_2",
                "artifact_ref": "scan/02.json",
            },
            "observed_at": "2026-11-19T08:00:00Z",
        },
    ]
    inv_graph = build_graph(indicators, relationships)
    res = investigate_bfs(inv_graph, "dup-seed.example", max_depth=2)

    assert len(res.discovered_relationships) == 1
    assert res.duplicate_relationships_merged_count == 1
    rel = res.discovered_relationships[0]
    assert rel.relationship_ids == ["REL-A", "REL-B"]
    assert rel.confidence_score == 0.88  # Never inflated above single-record score
    assert len(rel.supporting_evidence) == 2
    assert {ev.observation_source for ev in rel.supporting_evidence} == {
        "tls_scanner_1",
        "tls_scanner_2",
    }
    assert rel.evidence_status == "verified"

    report = validate_investigation_result(res, inv_graph=inv_graph, strict_evidence=True)
    assert report.is_valid


def test_missing_malformed_and_inconsistent_evidence_handling() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "ev-test.example"},
        {"id": "IND-2", "type": "certificate", "value": "CERT-101"},
        {"id": "IND-3", "type": "tracking_id", "value": "TRACK-202"},
        {"id": "IND-4", "type": "upi", "value": "pay@upi.example"},
        {"id": "IND-5", "type": "phone", "value": "+91-0000000101"},
    ]
    relationships = [
        {"id": "REL-MISS", "source": "IND-1", "target": "IND-2", "type": "uses_certificate", "confidence": "high", "evidence": ""},
        {"id": "REL-MAL", "source": "IND-1", "target": "IND-3", "type": "contains_tracking_id", "confidence": "high", "evidence": {"bad": 1}},
        {"id": "REL-INC", "source": "IND-1", "target": "IND-4", "type": "references_upi", "confidence": "high", "evidence": "unrelated-site.example uses certificate CERT-999"},
        {
            "id": "REL-MULTI",
            "source": "IND-1",
            "target": "IND-5",
            "type": "references_phone",
            "confidence": "high",
            "evidence": [
                {"summary": "ev-test.example lists helpline +91-0000000101", "observation_source": "dom_parser", "artifact_ref": "dom/1.json"},
                {"summary": "ev-test.example footer shows +91-0000000101", "observation_source": "ocr_snapshot", "artifact_ref": "img/1.png"},
            ],
        },
    ]
    inv_graph = build_graph(indicators, relationships)
    res = investigate_bfs(inv_graph, "ev-test.example", max_depth=2)
    by_id = {r.id: r for r in res.discovered_relationships}

    assert by_id["REL-MISS"].evidence_status == "missing"
    assert by_id["REL-MISS"].evidence == ""
    assert "not verified" in by_id["REL-MISS"].explanation.lower()

    assert by_id["REL-MAL"].evidence_status == "malformed"
    assert "not verified" in by_id["REL-MAL"].explanation.lower()

    assert by_id["REL-INC"].evidence_status == "inconsistent"
    assert "not verified" in by_id["REL-INC"].explanation.lower()

    assert by_id["REL-MULTI"].evidence_status == "verified"
    assert len(by_id["REL-MULTI"].supporting_evidence) == 2

    # Non-strict structural validation passes because unverified statuses are honestly disclosed
    report = validate_investigation_result(res, inv_graph=inv_graph, strict_evidence=False)
    assert report.is_valid
    assert len(report.warnings) == 3

    # Strict evidence validation flags the 3 unverified edges
    strict_report = validate_investigation_result(res, inv_graph=inv_graph, strict_evidence=True)
    assert not strict_report.is_valid
    assert len(strict_report.errors) == 3


def test_invalid_confidence_values_flagged_and_rejected() -> None:
    indicators = [
        {"id": "IND-1", "type": "domain", "value": "conf-test.example"},
        {"id": "IND-2", "type": "certificate", "value": "CERT-101"},
        {"id": "IND-3", "type": "certificate", "value": "CERT-102"},
        {"id": "IND-4", "type": "certificate", "value": "CERT-103"},
    ]
    relationships = [
        {"id": "REL-NEG", "source": "IND-1", "target": "IND-2", "type": "uses_certificate", "confidence": -0.2, "evidence": "conf-test.example uses CERT-101"},
        {"id": "REL-HIGH", "source": "IND-1", "target": "IND-3", "type": "uses_certificate", "confidence": 1.5, "evidence": "conf-test.example uses CERT-102"},
        {"id": "REL-NAN", "source": "IND-1", "target": "IND-4", "type": "uses_certificate", "confidence": float("nan"), "evidence": "conf-test.example uses CERT-103"},
    ]
    inv_graph = build_graph(indicators, relationships)
    assert len(inv_graph.warnings) == 3

    res = investigate_bfs(inv_graph, "conf-test.example", max_depth=2)
    assert res.discovered_entities == []
    assert len(res.rejected_relationships) == 3
    assert all(not r.confidence_valid and r.confidence_score == 0.0 for r in res.rejected_relationships)


def test_output_validation_catches_unsupported_explanation_and_graph_mismatch() -> None:
    indicators, relationships = _sample_records()
    inv_graph = build_graph(indicators, relationships)
    res = investigate_bfs(inv_graph, "seed.example", max_depth=2)

    tampered_rel = replace(
        res.discovered_relationships[0],
        explanation="Fabricated causal claim without mentioning endpoints or score.",
    )
    tampered_res = replace(
        res,
        discovered_relationships=[tampered_rel] + res.discovered_relationships[1:],
    )
    report = validate_investigation_result(tampered_res, inv_graph=inv_graph)
    assert not report.is_valid
    assert any("explanation" in err.lower() for err in report.errors)
