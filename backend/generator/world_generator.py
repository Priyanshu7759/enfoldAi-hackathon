"""Orchestrator and CLI for generating the deterministic synthetic world dataset.

Usage (from repo root):
    python -m backend.generator.world_generator
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
from typing import Any

from backend.engine.policy import POLICY
from backend.generator.campaign_generator import generate_campaigns
from backend.generator.decoy_generator import generate_decoys_and_noise

SEED = 42
WINDOW_START = datetime(2026, 11, 15, 0, 0, 0, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 11, 30, 23, 59, 0, tzinfo=timezone.utc)
TOTAL_WINDOW_MINUTES = int((WINDOW_END - WINDOW_START).total_seconds() // 60)

EVIDENCE_TEMPLATES: dict[str, str] = {
    "uses_certificate": "{source} uses certificate {target}",
    "uses_phishing_kit": "{source} uses phishing kit {target}",
    "contains_tracking_id": "{source} contains tracking ID {target}",
    "references_upi": "{source} references UPI ID {target}",
    "references_phone": "{source} references phone number {target}",
    "references_email": "{source} references contact email {target}",
    "hosted_on_ip": "{source} is hosted on IP {target}",
    "hosted_by_provider": "{source} is hosted by provider {target}",
}


def _format_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def build_world(seed: int = SEED) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build deterministic world, relationships, and isolated answer-key payloads."""
    rng = random.Random(seed)
    indicators: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []
    indicators_by_id: dict[str, dict[str, Any]] = {}
    seen_values: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    def _random_first_seen() -> str | None:
        if rng.random() < 0.10:
            return None
        offset_mins = rng.randint(0, TOTAL_WINDOW_MINUTES - 60)
        return _format_iso(WINDOW_START + timedelta(minutes=offset_mins))

    def _random_observed_at(src_first: str | None, tgt_first: str | None) -> str | None:
        if rng.random() < 0.10:
            return None
        candidates = [dt for dt in (_parse_iso(src_first), _parse_iso(tgt_first)) if dt is not None]
        floor_dt = max(candidates) if candidates else WINDOW_START
        if floor_dt >= WINDOW_END:
            return _format_iso(WINDOW_END)
        span_mins = int((WINDOW_END - floor_dt).total_seconds() // 60)
        offset_mins = rng.randint(0, span_mins)
        return _format_iso(floor_dt + timedelta(minutes=offset_mins))

    def add_indicator(
        ind_type: str,
        value: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if value in seen_values:
            raise ValueError(f"Duplicate indicator value generated: {value}")
        seen_values.add(value)
        ind_id = f"IND-{len(indicators) + 1:04d}"
        record: dict[str, Any] = {
            "id": ind_id,
            "type": ind_type,
            "value": value,
            "first_seen": _random_first_seen(),
            "metadata": dict(sorted((metadata or {}).items())),
        }
        indicators.append(record)
        indicators_by_id[ind_id] = record
        return record

    def add_relationship(source_id: str, target_id: str, rel_type: str) -> dict[str, Any]:
        edge_key = (source_id, target_id, rel_type)
        if edge_key in seen_edges:
            raise ValueError(f"Duplicate relationship edge generated: {edge_key}")
        if rel_type not in POLICY:
            raise ValueError(f"Relationship type '{rel_type}' missing from POLICY")
        seen_edges.add(edge_key)

        src_rec = indicators_by_id[source_id]
        tgt_rec = indicators_by_id[target_id]
        rel_id = f"REL-{len(relationships) + 1:04d}"
        template = EVIDENCE_TEMPLATES[rel_type]
        evidence = template.format(source=src_rec["value"], target=tgt_rec["value"])
        observed_at = _random_observed_at(src_rec["first_seen"], tgt_rec["first_seen"])

        record: dict[str, Any] = {
            "id": rel_id,
            "source": source_id,
            "target": target_id,
            "type": rel_type,
            "confidence": POLICY[rel_type]["confidence"],
            "evidence": evidence,
            "observed_at": observed_at,
        }
        relationships.append(record)
        return record

    campaigns_data = generate_campaigns(rng, add_indicator, add_relationship)
    legitimate_values, decoys = generate_decoys_and_noise(
        rng, campaigns_data, add_indicator, add_relationship
    )

    world_payload = {
        "seed": seed,
        "indicators": sorted(indicators, key=lambda item: item["id"]),
    }
    relationships_payload = {
        "seed": seed,
        "relationships": sorted(relationships, key=lambda item: item["id"]),
    }
    answer_key_payload = {
        "seed": seed,
        "campaigns": {
            key: sorted(campaigns_data[key]["all_values"])
            for key in sorted(campaigns_data.keys())
        },
        "legitimate": sorted(legitimate_values),
        "decoys": [
            {"type": d["type"], "indicators": sorted(d["indicators"])}
            for d in decoys
        ],
    }

    return world_payload, relationships_payload, answer_key_payload


def write_world_files(
    repo_root: Path | None = None,
    seed: int = SEED,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Generate and deterministically write world, relationships, and answer-key JSON files."""
    root = repo_root or Path(__file__).resolve().parent.parent.parent
    data_dir = root / "data"
    eval_dir = root / "evaluation"
    data_dir.mkdir(parents=True, exist_ok=True)
    eval_dir.mkdir(parents=True, exist_ok=True)

    world_payload, relationships_payload, answer_key_payload = build_world(seed=seed)

    (data_dir / "world.json").write_text(
        json.dumps(world_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (data_dir / "relationships.json").write_text(
        json.dumps(relationships_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (eval_dir / "answer_key.json").write_text(
        json.dumps(answer_key_payload, indent=2) + "\n",
        encoding="utf-8",
    )

    return world_payload, relationships_payload, answer_key_payload


def print_summary(
    world_payload: dict[str, Any],
    relationships_payload: dict[str, Any],
    answer_key_payload: dict[str, Any],
) -> None:
    """Print deterministic generation statistics."""
    type_counts = Counter(ind["type"] for ind in world_payload["indicators"])
    print(f"Generated {len(world_payload['indicators'])} indicators (seed={world_payload['seed']}):")
    for ind_type in sorted(type_counts):
        print(f"  - {ind_type}: {type_counts[ind_type]}")

    print(f"Total relationships: {len(relationships_payload['relationships'])}")
    print("Campaign indicator counts:")
    for camp_key, values in sorted(answer_key_payload["campaigns"].items()):
        print(f"  - Campaign {camp_key}: {len(values)}")

    print(f"Legitimate noise indicators: {len(answer_key_payload['legitimate'])}")
    print("Decoys:")
    for decoy in answer_key_payload["decoys"]:
        print(f"  - {decoy['type']}: {len(decoy['indicators'])} indicators")


def main() -> None:
    """CLI entrypoint for `python -m backend.generator.world_generator`."""
    world_payload, relationships_payload, answer_key_payload = write_world_files()
    print_summary(world_payload, relationships_payload, answer_key_payload)


if __name__ == "__main__":
    main()
