"""Validation suite for generated synthetic world, relationships, and answer key.

Usage (from repo root):
    python -m backend.generator.validate_world
"""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.engine.policy import POLICY, STRONG_RELATIONSHIP_TYPES
from backend.generator.world_generator import write_world_files

ALLOWED_IP_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
DOMAIN_RE = re.compile(r"^[a-z0-9.-]+\.example$")
UPI_RE = re.compile(r"^[a-z0-9._-]+@upi\.example$")
EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@([a-z0-9.-]+\.example)$")
PHONE_RE = re.compile(r"^\+91-0000000\d{3}$")
CERT_RE = re.compile(r"^CERT-\d{3,}$")
TRACK_RE = re.compile(r"^TRACK-\d{3,}$")
KIT_RE = re.compile(r"^KIT-[A-Z0-9_-]+$")

DATE_MIN = datetime(2026, 11, 15, 0, 0, 0, tzinfo=timezone.utc)
DATE_MAX = datetime(2026, 11, 30, 23, 59, 59, tzinfo=timezone.utc)

FORBIDDEN_TERMS = (
    "campaign a",
    "campaign b",
    "campaign c",
    "fake e-challan",
    "fake_echallan",
    "fake bank kyc",
    "fake_bank_kyc",
    "fake courier",
    "fake_courier",
    "scam",
    "decoy",
    "legitimate",
    "ground_truth",
)


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_validations(repo_root: Path = REPO_ROOT) -> bool:
    """Run all validation checks, printing PASS/FAIL per check."""
    world_path = repo_root / "data" / "world.json"
    rel_path = repo_root / "data" / "relationships.json"
    ak_path = repo_root / "evaluation" / "answer_key.json"

    world = json.loads(world_path.read_text(encoding="utf-8"))
    rels = json.loads(rel_path.read_text(encoding="utf-8"))
    answer_key = json.loads(ak_path.read_text(encoding="utf-8"))

    indicators = world["indicators"]
    relationships = rels["relationships"]
    by_id = {ind["id"]: ind for ind in indicators}
    by_value = {ind["value"]: ind for ind in indicators}

    all_passed = True

    def check(name: str, fn: Callable[[], tuple[bool, str]]) -> None:
        nonlocal all_passed
        ok, detail = fn()
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name}: {detail}")
        if not ok:
            all_passed = False

    def check_indicator_count() -> tuple[bool, str]:
        count = len(indicators)
        return count >= 300, f"{count} indicators (required >= 300, target 400-500)"

    def check_campaign_count() -> tuple[bool, str]:
        camps = answer_key.get("campaigns", {})
        ok = len(camps) >= 3 and all(len(v) > 0 for v in camps.values())
        return ok, f"{len(camps)} campaigns ({sorted(camps.keys())})"

    def check_decoys() -> tuple[bool, str]:
        decoy_list = answer_key.get("decoys", [])
        by_type = {d["type"]: d["indicators"] for d in decoy_list}
        required = {"shared_hosting", "shared_phishing_kit", "shared_provider", "generic_tracking_id"}
        if not required.issubset(by_type.keys()):
            return False, f"Missing decoy types: {sorted(required - set(by_type.keys()))}"

        # Structural verification on actual graph edges
        deg_by_target: dict[str, list[dict]] = defaultdict(list)
        for rel in relationships:
            deg_by_target[rel["target"]].append(rel)

        # Decoy 1: >=3 legit domains hosted_on_ip same IP as >=1 scam domain
        legit_set = set(answer_key["legitimate"])
        scam_set = {val for vals in answer_key["campaigns"].values() for val in vals}
        shared_ip_ok = False
        for ind in indicators:
            if ind["type"] == "ip":
                sources = [
                    by_id[r["source"]]["value"]
                    for r in deg_by_target[ind["id"]]
                    if r["type"] == "hosted_on_ip"
                ]
                legit_cnt = sum(1 for v in sources if v in legit_set)
                scam_cnt = sum(1 for v in sources if v in scam_set)
                if legit_cnt >= 3 and scam_cnt >= 1:
                    shared_ip_ok = True
                    break

        # Decoy 2: Campaign B domain uses Campaign A phishing kit while keeping B strong links
        camp_b_vals = set(answer_key["campaigns"]["B"])
        camp_a_kits = {
            v for v in answer_key["campaigns"]["A"] if by_value[v]["type"] == "phishing_kit"
        }
        shared_kit_ok = any(
            by_id[r["source"]]["value"] in camp_b_vals
            and by_id[r["target"]]["value"] in camp_a_kits
            and r["type"] == "uses_phishing_kit"
            for r in relationships
        )

        # Decoy 3: provider with hosted_by_provider edges to 40+ mixed legit & scam domains
        provider_ok = False
        for ind in indicators:
            if ind["type"] == "provider":
                sources = [
                    by_id[r["source"]]["value"]
                    for r in deg_by_target[ind["id"]]
                    if r["type"] == "hosted_by_provider"
                ]
                if (
                    len(sources) >= 40
                    and any(v in legit_set for v in sources)
                    and any(v in scam_set for v in sources)
                ):
                    provider_ok = True
                    break

        # Decoy 4: generic tracking_id with degree > 25 (mostly legit + 1-2 scam)
        tracker_ok = False
        for ind in indicators:
            if ind["type"] == "tracking_id":
                sources = [
                    by_id[r["source"]]["value"]
                    for r in deg_by_target[ind["id"]]
                    if r["type"] == "contains_tracking_id"
                ]
                legit_cnt = sum(1 for v in sources if v in legit_set)
                scam_cnt = sum(1 for v in sources if v in scam_set)
                if len(sources) > 25 and legit_cnt >= 25 and 1 <= scam_cnt <= 2:
                    tracker_ok = True
                    break

        ok = shared_ip_ok and shared_kit_ok and provider_ok and tracker_ok
        detail = (
            f"shared_hosting={shared_ip_ok}, shared_kit={shared_kit_ok}, "
            f"shared_provider={provider_ok}, generic_tracker={tracker_ok}"
        )
        return ok, detail

    def check_ip_ranges() -> tuple[bool, str]:
        bad = []
        for ind in indicators:
            if ind["type"] == "ip":
                ip_obj = ipaddress.ip_address(ind["value"])
                if not any(ip_obj in net for net in ALLOWED_IP_NETS):
                    bad.append(ind["value"])
        return len(bad) == 0, f"{len(bad)} out-of-range IPs"

    def check_fictional_formats() -> tuple[bool, str]:
        bad = []
        for ind in indicators:
            t, v = ind["type"], ind["value"]
            if t == "domain" and not DOMAIN_RE.match(v):
                bad.append((t, v))
            elif t == "phone" and not PHONE_RE.match(v):
                bad.append((t, v))
            elif t == "upi" and not UPI_RE.match(v):
                bad.append((t, v))
            elif t == "email":
                m = EMAIL_RE.match(v)
                if not m or "upi" in m.group(1):
                    bad.append((t, v))
            elif t == "certificate" and not CERT_RE.match(v):
                bad.append((t, v))
            elif t == "tracking_id" and not TRACK_RE.match(v):
                bad.append((t, v))
            elif t == "phishing_kit" and not KIT_RE.match(v):
                bad.append((t, v))
        return len(bad) == 0, f"{len(bad)} format violations {bad[:5]}"

    def check_uniqueness() -> tuple[bool, str]:
        ind_ids = [i["id"] for i in indicators]
        ind_vals = [i["value"] for i in indicators]
        rel_ids = [r["id"] for r in relationships]
        ok = (
            len(ind_ids) == len(set(ind_ids))
            and len(ind_vals) == len(set(ind_vals))
            and len(rel_ids) == len(set(rel_ids))
        )
        return ok, f"unique ids={len(set(ind_ids))}, values={len(set(ind_vals))}, rels={len(set(rel_ids))}"

    def check_relationship_endpoints() -> tuple[bool, str]:
        missing = [
            r["id"]
            for r in relationships
            if r["source"] not in by_id or r["target"] not in by_id
        ]
        return len(missing) == 0, f"{len(missing)} broken endpoints"

    def check_policy_confidence() -> tuple[bool, str]:
        mismatches = []
        for r in relationships:
            rule = POLICY.get(r["type"])
            if not rule or r["confidence"] != rule["confidence"]:
                mismatches.append(r["id"])
        return len(mismatches) == 0, f"{len(mismatches)} policy mismatches"

    def check_no_ground_truth_leak() -> tuple[bool, str]:
        world_blob = world_path.read_text(encoding="utf-8").lower()
        rel_blob = rel_path.read_text(encoding="utf-8").lower()
        hits = [term for term in FORBIDDEN_TERMS if term in world_blob or term in rel_blob]
        return len(hits) == 0, f"forbidden ground-truth terms found={hits}"

    def check_dates() -> tuple[bool, str]:
        bad_dates = []
        for ind in indicators:
            fs = ind.get("first_seen")
            if fs is not None:
                dt = _parse_iso(fs)
                if not (DATE_MIN <= dt <= DATE_MAX):
                    bad_dates.append(ind["id"])
        for rel in relationships:
            obs = rel.get("observed_at")
            if obs is not None:
                obs_dt = _parse_iso(obs)
                if not (DATE_MIN <= obs_dt <= DATE_MAX):
                    bad_dates.append(rel["id"])
                for endpoint_key in ("source", "target"):
                    ep_fs = by_id[rel[endpoint_key]].get("first_seen")
                    if ep_fs is not None and obs_dt < _parse_iso(ep_fs):
                        bad_dates.append(f"{rel['id']}<{endpoint_key}")
        return len(bad_dates) == 0, f"{len(bad_dates)} date violations {bad_dates[:5]}"

    def check_campaign_connectivity() -> tuple[bool, str]:
        adj: dict[str, set[str]] = defaultdict(set)
        for r in relationships:
            if r["type"] in STRONG_RELATIONSHIP_TYPES:
                adj[r["source"]].add(r["target"])
                adj[r["target"]].add(r["source"])

        disconnected = []
        for camp_key, vals in answer_key["campaigns"].items():
            camp_domain_ids = [
                by_value[v]["id"] for v in vals if by_value[v]["type"] == "domain"
            ]
            if not camp_domain_ids:
                disconnected.append(camp_key)
                continue
            visited: set[str] = {camp_domain_ids[0]}
            queue: deque[str] = deque([camp_domain_ids[0]])
            while queue:
                curr = queue.popleft()
                for nxt in adj.get(curr, ()):
                    if nxt not in visited:
                        visited.add(nxt)
                        queue.append(nxt)
            if not all(did in visited for did in camp_domain_ids):
                disconnected.append(camp_key)
        return len(disconnected) == 0, f"disconnected campaigns={disconnected}"

    def check_determinism() -> tuple[bool, str]:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            p1, p2 = Path(d1), Path(d2)
            write_world_files(repo_root=p1)
            write_world_files(repo_root=p2)
            files = (
                "data/world.json",
                "data/relationships.json",
                "evaluation/answer_key.json",
            )
            mismatches = [
                rel_p
                for rel_p in files
                if _sha256_file(p1 / rel_p) != _sha256_file(p2 / rel_p)
            ]
        return len(mismatches) == 0, f"hash mismatches across clean runs={mismatches}"

    def check_answer_key_isolation() -> tuple[bool, str]:
        restricted_paths = [
            repo_root / "backend" / "engine",
            repo_root / "backend" / "reports",
            repo_root / "backend" / "main.py",
        ]
        hits: list[str] = []
        for path in restricted_paths:
            if not path.exists():
                continue
            files = [path] if path.is_file() else list(path.rglob("*.py"))
            for file_path in files:
                text = file_path.read_text(encoding="utf-8")
                if "answer_key" in text:
                    hits.append(str(file_path.relative_to(repo_root)))
        return len(hits) == 0, f"operational references to answer_key={hits}"

    check("Indicator count >= 300", check_indicator_count)
    check("Campaigns >= 3", check_campaign_count)
    check("All 4 decoy types present & wired", check_decoys)
    check("IPs in RFC 5737 ranges", check_ip_ranges)
    check("Fictional indicator formats", check_fictional_formats)
    check("Unique IDs and values", check_uniqueness)
    check("Relationship endpoints exist", check_relationship_endpoints)
    check("Confidence matches POLICY", check_policy_confidence)
    check("No ground-truth leak in world/relationships", check_no_ground_truth_leak)
    check("Date bounds and ordering", check_dates)
    check("Campaign strong-edge connectivity", check_campaign_connectivity)
    check("Generator determinism (byte-identical)", check_determinism)
    check("Operational answer_key isolation", check_answer_key_isolation)

    return all_passed


def main() -> None:
    """CLI entrypoint for `python -m backend.generator.validate_world`."""
    passed = run_validations()
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
