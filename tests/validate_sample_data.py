"""Validation script for synthetic sample files under data/sample/."""

from __future__ import annotations

import ipaddress
import json
import re
from pathlib import Path

from backend.engine.policy import POLICY

ROOT = Path(__file__).resolve().parent.parent
WORLD_PATH = ROOT / "data" / "sample" / "world.sample.json"
REL_PATH = ROOT / "data" / "sample" / "relationships.sample.json"

DOC_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.example$")
EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@([a-z0-9.-]+\.example)$")
UPI_RE = re.compile(r"^[a-z0-9._-]+@upi\.example$")
PHONE_RE = re.compile(r"^\+91-0000000\d{3}$")


def validate_sample() -> None:
    world = json.loads(WORLD_PATH.read_text(encoding="utf-8"))
    rels = json.loads(REL_PATH.read_text(encoding="utf-8"))

    by_id = {}
    for ind in world["indicators"]:
        ind_id = ind["id"]
        assert ind_id not in by_id, f"Duplicate ID: {ind_id}"
        by_id[ind_id] = ind
        t, val = ind["type"], ind["value"]
        if t == "domain":
            assert DOMAIN_RE.match(val), f"Invalid domain: {val}"
        elif t == "ip":
            assert any(ipaddress.ip_address(val) in n for n in DOC_NETS), f"Invalid IP: {val}"
        elif t == "phone":
            assert PHONE_RE.match(val), f"Invalid phone: {val}"
        elif t == "upi":
            assert UPI_RE.match(val), f"Invalid upi: {val}"
        elif t == "email":
            m = EMAIL_RE.match(val)
            assert m and "upi" not in m.group(1), f"Invalid email: {val}"

    for rel in rels["relationships"]:
        assert rel["source"] in by_id, f"Missing source: {rel['source']}"
        assert rel["target"] in by_id, f"Missing target: {rel['target']}"
        assert rel["type"] in POLICY, f"Unknown type: {rel['type']}"
        assert rel["confidence"] == POLICY[rel["type"]]["confidence"]

    print(
        f"Sample validation passed: {len(world['indicators'])} indicators, "
        f"{len(rels['relationships'])} relationships."
    )


if __name__ == "__main__":
    validate_sample()
