"""Centralized relationship-specific confidence thresholds and edge evaluation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

from backend.engine.policy import POLICY

# Standard numeric mapping for qualitative confidence levels.
CONFIDENCE_LEVEL_SCORES: dict[str, float] = {
    "high": 0.90,
    "medium": 0.70,
    "low": 0.30,
    "very_low": 0.15,
}

# Centralized minimum confidence thresholds per relationship type.
# Weak contextual types (hosted_on_ip=0.30, hosted_by_provider=0.15) are intentionally
# below their thresholds so they do not expand the investigation graph.
DEFAULT_RELATIONSHIP_THRESHOLDS: dict[str, float] = {
    "uses_certificate": 0.80,
    "uses_phishing_kit": 0.80,
    "contains_tracking_id": 0.80,
    "references_upi": 0.85,
    "references_phone": 0.80,
    "references_email": 0.65,
    "hosted_on_ip": 0.70,
    "hosted_by_provider": 0.70,
}

# Conservative fallback threshold for relationship types not explicitly configured.
DEFAULT_FALLBACK_THRESHOLD: float = 0.75


@dataclass(frozen=True)
class EdgeConfidenceDecision:
    """Result of evaluating an edge's confidence against its type threshold."""

    qualifies: bool
    relationship_type: str
    confidence_level: str
    confidence_score: float
    threshold_required: float
    is_valid_confidence: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "qualifies": self.qualifies,
            "relationship_type": self.relationship_type,
            "confidence_level": self.confidence_level,
            "confidence_score": self.confidence_score,
            "threshold_required": self.threshold_required,
            "is_valid_confidence": self.is_valid_confidence,
            "reason": self.reason,
        }


def resolve_confidence(
    raw_confidence: Any,
    relationship_type: str | None = None,
) -> tuple[float, str, bool]:
    """Safely convert a raw confidence value into (score, level, is_valid).

    Missing, null, boolean, out-of-range, NaN/Inf, or unknown values resolve to
    score 0.0 and is_valid=False so they are never treated as high confidence.
    """
    if raw_confidence is None or isinstance(raw_confidence, bool):
        return 0.0, "missing", False

    if isinstance(raw_confidence, (int, float)):
        score = float(raw_confidence)
        if math.isnan(score) or math.isinf(score) or not (0.0 <= score <= 1.0):
            return 0.0, "invalid", False
        if score >= 0.80:
            level = "high"
        elif score >= 0.55:
            level = "medium"
        elif score >= 0.25:
            level = "low"
        else:
            level = "very_low"
        return score, level, True

    if isinstance(raw_confidence, str):
        normalized = raw_confidence.strip().lower()
        if not normalized:
            return 0.0, "missing", False

        # Accept numeric string values safely (e.g. "0.85")
        try:
            numeric = float(normalized)
        except ValueError:
            numeric = None
        if numeric is not None:
            return resolve_confidence(numeric, relationship_type=relationship_type)

        if normalized in CONFIDENCE_LEVEL_SCORES:
            policy_rule = POLICY.get(relationship_type or "")
            if policy_rule and policy_rule["confidence"] == normalized:
                return float(policy_rule["score"]), normalized, True
            return CONFIDENCE_LEVEL_SCORES[normalized], normalized, True

    return 0.0, "invalid", False


class ConfidencePolicy:
    """Configurable, centralized threshold evaluator for graph relationships."""

    def __init__(
        self,
        thresholds: Mapping[str, float] | None = None,
        fallback_threshold: float = DEFAULT_FALLBACK_THRESHOLD,
    ) -> None:
        merged = dict(DEFAULT_RELATIONSHIP_THRESHOLDS)
        if thresholds:
            for rel_type, min_score in thresholds.items():
                score = float(min_score)
                if math.isnan(score) or math.isinf(score) or not (0.0 <= score <= 1.0):
                    raise ValueError(
                        f"Threshold for '{rel_type}' must be between 0.0 and 1.0, got {min_score!r}"
                    )
                merged[rel_type] = score
        if not (0.0 <= fallback_threshold <= 1.0):
            raise ValueError(f"fallback_threshold must be in [0.0, 1.0], got {fallback_threshold!r}")
        self.thresholds: dict[str, float] = merged
        self.fallback_threshold: float = float(fallback_threshold)

    def get_threshold(self, relationship_type: str) -> float:
        """Return the configured minimum confidence score for a relationship type."""
        return self.thresholds.get(relationship_type, self.fallback_threshold)

    def evaluate_edge(
        self,
        relationship_type: str,
        raw_confidence: Any,
    ) -> EdgeConfidenceDecision:
        """Evaluate whether an edge satisfies its relationship-specific threshold."""
        rel_type = (relationship_type or "").strip()
        threshold = self.get_threshold(rel_type)
        score, level, is_valid = resolve_confidence(raw_confidence, relationship_type=rel_type)

        if not is_valid:
            return EdgeConfidenceDecision(
                qualifies=False,
                relationship_type=rel_type,
                confidence_level=level,
                confidence_score=0.0,
                threshold_required=threshold,
                is_valid_confidence=False,
                reason=(
                    f"Missing or invalid confidence ({raw_confidence!r}) for relationship "
                    f"type '{rel_type}'; rejected against threshold {threshold:.2f}."
                ),
            )

        if score < threshold:
            return EdgeConfidenceDecision(
                qualifies=False,
                relationship_type=rel_type,
                confidence_level=level,
                confidence_score=score,
                threshold_required=threshold,
                is_valid_confidence=True,
                reason=(
                    f"Confidence {score:.2f} ({level}) is below minimum threshold "
                    f"{threshold:.2f} for relationship type '{rel_type}'."
                ),
            )

        return EdgeConfidenceDecision(
            qualifies=True,
            relationship_type=rel_type,
            confidence_level=level,
            confidence_score=score,
            threshold_required=threshold,
            is_valid_confidence=True,
            reason=(
                f"Confidence {score:.2f} ({level}) meets minimum threshold "
                f"{threshold:.2f} for relationship type '{rel_type}'."
            ),
        )


def validate_confidence_score(score: Any) -> bool:
    """Return True only if score is a finite float/int within [0.0, 1.0]."""
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return False
    val = float(score)
    return not math.isnan(val) and not math.isinf(val) and 0.0 <= val <= 1.0


def select_canonical_decision(
    decisions: list[EdgeConfidenceDecision],
) -> tuple[EdgeConfidenceDecision, bool]:
    """Select a deterministic confidence decision across duplicate edge records.

    Never boosts or sums confidence across multiple records; returns the canonical
    decision and whether any conflicting scores were detected.
    """
    if not decisions:
        raise ValueError("decisions must not be empty")
    valid = [d for d in decisions if d.is_valid_confidence]
    pool = valid if valid else decisions
    # Pick highest valid single-record score (tie-broken by level/type), never inflating above it.
    best = max(pool, key=lambda d: (d.confidence_score, d.qualifies))
    distinct_scores = {round(d.confidence_score, 6) for d in valid}
    has_conflict = len(distinct_scores) > 1
    return best, has_conflict
