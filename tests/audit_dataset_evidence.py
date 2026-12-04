"""Verify dataset evidence sufficiency for Part C Case File generation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.reports.evidence_contract import (
    REPORT_SECTION_EVIDENCE_REQUIREMENTS,
    audit_dataset_evidence,
)


def main() -> None:
    world_path = ROOT / "data" / "world.json"
    rel_path = ROOT / "data" / "relationships.json"

    world_data = json.loads(world_path.read_text(encoding="utf-8"))
    relationships_data = json.loads(rel_path.read_text(encoding="utf-8"))

    summary = audit_dataset_evidence(world_data, relationships_data)
    assert summary.report_ready, f"Dataset not report-ready: {summary.gaps_detected}"
    assert len(REPORT_SECTION_EVIDENCE_REQUIREMENTS) == 8

    print(summary.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
