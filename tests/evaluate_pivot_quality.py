"""Reproducible Pivot Engine quality evaluator: checks SLA, false links, and Case File readiness.

Intended solely for evaluation/QA (reads evaluation/answer_key.json for leak checks).
Operational engine and report modules must never import this file.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any


def evaluate_pivot_engine(project_root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(project_root))
    from backend.engine import GraphInvestigationEngine  # type: ignore

    world_path = project_root / "data" / "world.json"
    rel_path = project_root / "data" / "relationships.json"
    key_path = project_root / "evaluation" / "answer_key.json"

    engine = GraphInvestigationEngine.from_files(
        world_path=str(world_path),
        relationships_path=str(rel_path),
    )
    world = json.loads(world_path.read_text(encoding="utf-8"))
    answer_key = json.loads(key_path.read_text(encoding="utf-8"))

    val_to_camp: dict[str, set[str]] = {}
    for camp, vals in answer_key["campaigns"].items():
        for v in vals:
            val_to_camp.setdefault(v, set()).add(camp)
    legit_set = set(answer_key["legitimate"])

    seedable_types = {"domain", "upi", "phone"}
    ind_by_val = {i["value"]: i for i in world["indicators"]}
    shared_kit_artifacts = {
        v
        for d in answer_key.get("decoys", [])
        if d.get("type") == "shared_phishing_kit"
        for v in d.get("indicators", [])
        if ind_by_val.get(v, {}).get("type") == "phishing_kit"
    }

    total_runs = 0
    legit_leaks = 0
    cross_camp_leaks = 0
    shared_kit_boundary_runs = 0
    max_ms = 0.0
    worst_legit_seed: tuple[str, int] = ("", 0)
    worst_cross_seed: tuple[str, int] = ("", 0)
    missing_explanation_flags: set[str] = set()

    for camp, vals in answer_key["campaigns"].items():
        for val in vals:
            rec = ind_by_val.get(val)
            if not rec or rec["type"] not in seedable_types:
                continue
            total_runs += 1
            t0 = time.perf_counter()
            res = engine.investigate(val, algorithm="bfs", max_depth=4)
            dt_ms = (time.perf_counter() - t0) * 1000
            max_ms = max(max_ms, dt_ms)

            disc_vals = [e.value for e in res.discovered_entities]
            legit_hits = [x for x in disc_vals if x in legit_set]
            raw_other_camp = [
                x for x in disc_vals if any(c != camp for c in val_to_camp.get(x, set()))
            ]
            other_camp_hits = [x for x in raw_other_camp if x not in shared_kit_artifacts]
            if any(x in shared_kit_artifacts for x in raw_other_camp):
                shared_kit_boundary_runs += 1
            if legit_hits:
                legit_leaks += 1
                if len(legit_hits) > worst_legit_seed[1]:
                    worst_legit_seed = (val, len(legit_hits))
            if other_camp_hits:
                cross_camp_leaks += 1
                if len(other_camp_hits) > worst_cross_seed[1]:
                    worst_cross_seed = (val, len(other_camp_hits))

            if res.rejected_relationships and not res.warnings:
                missing_explanation_flags.add(
                    "warnings_empty_despite_rejected_weak_relationships"
                )
            for rej in res.rejected_relationships:
                if not hasattr(rej, "observed_at"):
                    missing_explanation_flags.add("rejected_relationship_missing_observed_at")
                if "common" not in rej.rejection_reason.lower():
                    missing_explanation_flags.add(
                        "rejection_reason_lacks_non_attribution_explanation"
                    )
            for rel in res.discovered_relationships:
                if not hasattr(rel, "source_type") or not hasattr(rel, "target_type"):
                    missing_explanation_flags.add("qualifying_relationship_missing_endpoint_types")

    return {
        "total_campaign_seed_runs": total_runs,
        "max_execution_ms": round(max_ms, 2),
        "sla_under_10s_passed": max_ms < 10_000.0,
        "runs_leaking_legitimate_nodes": legit_leaks,
        "worst_legitimate_leak_seed": {
            "seed": worst_legit_seed[0],
            "legitimate_nodes_leaked": worst_legit_seed[1],
        },
        "runs_leaking_cross_campaign": cross_camp_leaks,
        "runs_citing_shared_kit_boundary": shared_kit_boundary_runs,
        "worst_cross_campaign_seed": {
            "seed": worst_cross_seed[0],
            "other_campaign_nodes_leaked": worst_cross_seed[1],
        },
        "case_file_and_explanation_gaps": sorted(missing_explanation_flags),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Pivot Engine quality and leaks.")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to project root containing backend/, data/, evaluation/",
    )
    args = parser.parse_args()
    report = evaluate_pivot_engine(args.project_root.resolve())
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
