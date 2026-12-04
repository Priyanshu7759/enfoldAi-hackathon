"""Chronological timeline generator strictly backed by dataset timestamps.

Never fabricates dates: records without ``first_seen`` / ``observed_at`` are
explicitly flagged with ``date_status = "Date not available in dataset"``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, List, Optional, Tuple

from backend.models.schemas import TimelineEvent
from backend.reports.evidence_contract import (
    NormalizedEvidenceIndicator,
    NormalizedEvidenceRelationship,
)

MISSING_DATE_LABEL = "Date not available in dataset"


def _parse_sort_key(raw_date: Optional[str]) -> Tuple[int, str]:
    """Return a deterministic sort key putting valid ISO dates before missing dates."""
    if not raw_date or not str(raw_date).strip():
        return (1, "")
    text = str(raw_date).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return (0, parsed.isoformat())
    except ValueError:
        return (0, text)


def _format_category_label(category_value: str) -> str:
    return category_value.replace("_", " ").upper()


def build_timeline(
    indicators: Iterable[NormalizedEvidenceIndicator],
    relationships: Iterable[NormalizedEvidenceRelationship],
) -> List[TimelineEvent]:
    """Build a chronological timeline strictly from indicator and relationship dates."""
    events: List[TimelineEvent] = []
    seen_keys: set[Tuple[str, Optional[str], str]] = set()

    for ind in indicators:
        cat_label = _format_category_label(ind.category.value)
        first_seen = ind.first_seen.strip() if isinstance(ind.first_seen, str) and ind.first_seen.strip() else None
        key = (ind.id, first_seen, "first_seen")
        if key not in seen_keys:
            seen_keys.add(key)
            events.append(
                TimelineEvent(
                    event_date=first_seen,
                    date_status="recorded" if first_seen else MISSING_DATE_LABEL,
                    indicator_id=ind.id,
                    indicator_value=ind.value,
                    event_description=(
                        f"{cat_label} '{ind.value}' first recorded in synthetic dataset."
                        if first_seen
                        else f"{cat_label} '{ind.value}' present in dataset (observation date not available)."
                    ),
                    supporting_record_id=ind.id,
                )
            )

        last_seen = ind.last_seen.strip() if isinstance(ind.last_seen, str) and ind.last_seen.strip() else None
        if last_seen and last_seen != first_seen:
            last_key = (ind.id, last_seen, "last_seen")
            if last_key not in seen_keys:
                seen_keys.add(last_key)
                events.append(
                    TimelineEvent(
                        event_date=last_seen,
                        date_status="recorded",
                        indicator_id=ind.id,
                        indicator_value=ind.value,
                        event_description=f"{cat_label} '{ind.value}' last observed active in synthetic dataset.",
                        supporting_record_id=ind.id,
                    )
                )

    for rel in relationships:
        obs = rel.observed_at.strip() if isinstance(rel.observed_at, str) and rel.observed_at.strip() else None
        rel_key = (rel.id, obs, "observed_at")
        if rel_key in seen_keys:
            continue
        seen_keys.add(rel_key)
        rel_label = rel.relationship_type.value.replace("_", " ")
        desc = (
            f"Observed '{rel_label}' link: {rel.source_value} -> {rel.target_value} "
            f"({rel.confidence_level.value} confidence)."
        )
        events.append(
            TimelineEvent(
                event_date=obs,
                date_status="recorded" if obs else MISSING_DATE_LABEL,
                indicator_id=rel.source_id,
                indicator_value=f"{rel.source_value} -> {rel.target_value}",
                event_description=desc,
                supporting_record_id=rel.id,
            )
        )

    events.sort(key=lambda e: (_parse_sort_key(e.event_date), e.supporting_record_id))
    return events
