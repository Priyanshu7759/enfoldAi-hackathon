"""Validation script for synthetic sample dataset integrity and safety rules."""

from __future__ import annotations

import ipaddress
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORLD_PATH = ROOT / "data" / "world.json"
REL_PATH = ROOT / "data" / "relationships.json"
ANSWER_KEY_PATH = ROOT / "evaluation" / "answer_key.json"

DOC_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.example$")
EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@[a-z0-9.-]+\.example$")
UPI_RE = re.compile(r"^[a-z0-9._-]+@[a-z0-9.-]+\.example$")
PHONE_RE = re.compile(r"^\+91-000000\d{4}$")

FORBIDDEN_LEAK_TERMS = ("scam", "legitimate", "decoy", "campaign_id")


def validate_all() -> None:
    world = json.loads(WORLD_PATH.read_text(encoding="utf-8"))
    rels = json.loads(REL_PATH.read_text(encoding="utf-8"))
    answer_key = json.loads(ANSWER_KEY_PATH.read_text(encoding="utf-8"))

    indicators = world["indicators"]
    relationships = rels["relationships"]

    assert world["indicator_count"] == len(indicators), "indicator_count mismatch"
    assert rels["relationship_count"] == len(relationships), "relationship_count mismatch"

    by_id = {}
    for ind in indicators:
        ind_id = ind["id"]
        assert ind_id not in by_id, f"Duplicate indicator id: {ind_id}"
        by_id[ind_id] = ind

        t = ind["type"]
        val = ind["value"]
        if t == "domain":
            assert DOMAIN_RE.match(val), f"Unsafe domain: {val}"
        elif t == "ip_address":
            ip_obj = ipaddress.ip_address(val)
            assert any(ip_obj in net for net in DOC_NETS), f"Non-RFC5737 IP: {val}"
        elif t == "phone_number":
            assert PHONE_RE.match(val), f"Unsafe phone: {val}"
        elif t in ("upi_id", "email"):
            pat = UPI_RE if t == "upi_id" else EMAIL_RE
            assert pat.match(val), f"Unsafe {t}: {val}"

        blob = json.dumps({"metadata": ind["metadata"], "tags": ind["tags"]}).lower()
        for term in FORBIDDEN_LEAK_TERMS:
            assert term not in blob, f"Ground-truth leak term '{term}' in {ind_id}"

    rel_ids = set()
    for rel in relationships:
        rid = rel["id"]
        assert rid not in rel_ids, f"Duplicate relationship id: {rid}"
        rel_ids.add(rid)
        assert rel["source_id"] in by_id, f"Missing source_id: {rel['source_id']}"
        assert rel["target_id"] in by_id, f"Missing target_id: {rel['target_id']}"
        assert 0.0 <= rel["confidence_score"] <= 1.0

    # Verify answer key covers all indicators and keeps >=3 campaigns + >=3 decoy types
    truth = answer_key["indicator_truth"]
    assert set(truth.keys()) == set(by_id.keys()), "Answer key must map every indicator ID"
    assert len(answer_key["campaigns"]) >= 3, "At least 3 campaigns required"
    decoy_types = {entry["decoy_type"] for entry in truth.values() if entry["decoy_type"] != "none"}
    assert len(decoy_types) >= 3, f"At least 3 decoy types required, got {decoy_types}"

    print(
        f"Validation passed: {len(indicators)} indicators, "
        f"{len(relationships)} relationships, "
        f"{len(answer_key['campaigns'])} campaigns, "
        f"{len(decoy_types)} decoy types ({sorted(decoy_types)})."
    )


if __name__ == "__main__":
    validate_all()
