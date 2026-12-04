"""Evidence validation, provenance preservation, and factual relationship explanations."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Literal

EvidenceStatus = Literal["verified", "missing", "malformed", "inconsistent"]

# Expected semantic keywords per relationship type for consistency checks when
# evidence text discusses the relationship type alongside entities.
RELATIONSHIP_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "uses_certificate": ("cert", "certificate", "tls", "ssl", "fingerprint"),
    "uses_phishing_kit": ("kit", "template", "phish", "codebase"),
    "contains_tracking_id": ("track", "tracking", "analytics", "tag", "metric", "cdn"),
    "references_upi": ("upi", "vpa", "payment", "pay"),
    "references_phone": ("phone", "helpline", "contact", "number", "call"),
    "references_email": ("email", "mail", "contact", "inbox"),
    "hosted_on_ip": ("ip", "host", "hosted", "resolves", "server"),
    "hosted_by_provider": ("provider", "asn", "host", "hosted", "cloud"),
}

_MIN_EVIDENCE_LEN = 4
_NON_WORD_RE = re.compile(r"[^a-z0-9@.+_-]+")


@dataclass(frozen=True)
class EvidenceRecordItem:
    """Validated evidence entry with provenance metadata."""

    source_relationship_id: str
    text: str
    status: EvidenceStatus
    observation_source: str | None = None
    artifact_ref: str | None = None
    observed_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_relationship_id": self.source_relationship_id,
            "text": self.text,
            "status": self.status,
            "observation_source": self.observation_source,
            "artifact_ref": self.artifact_ref,
            "observed_at": self.observed_at,
            "metadata": dict(self.metadata),
            "issues": list(self.issues),
        }


@dataclass(frozen=True)
class EvidenceValidationSummary:
    """Aggregated evidence validation result for a relationship."""

    status: EvidenceStatus
    is_valid: bool
    primary_text: str
    records: list[EvidenceRecordItem]
    issues: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "is_valid": self.is_valid,
            "primary_text": self.primary_text,
            "records": [rec.to_dict() for rec in self.records],
            "issues": list(self.issues),
        }


def _contains_entity_reference(
    text_lower: str,
    source_id: str,
    target_id: str,
    source_value: str,
    target_value: str,
) -> bool:
    candidates = [
        source_value.strip().lower(),
        target_value.strip().lower(),
        source_id.strip().lower(),
        target_id.strip().lower(),
    ]
    return any(cand and cand in text_lower for cand in candidates)


def _has_contradictory_relationship_claim(text_lower: str, rel_type: str) -> bool:
    """Detect when evidence explicitly asserts a different relationship domain without matching keywords."""
    own_keywords = RELATIONSHIP_TYPE_KEYWORDS.get(rel_type, ())
    if any(kw in text_lower for kw in own_keywords):
        return False

    # Check if text explicitly names another relationship type's unmistakable artifact
    tokens = set(_NON_WORD_RE.split(text_lower))
    for other_type, other_kws in RELATIONSHIP_TYPE_KEYWORDS.items():
        if other_type == rel_type:
            continue
        strong_markers = [kw for kw in other_kws if len(kw) >= 4 and kw not in ("host", "hosted", "contact")]
        if any(marker in tokens for marker in strong_markers):
            return True
    return False


def _validate_single_evidence_item(
    item: Any,
    *,
    rel_id: str,
    rel_type: str,
    source_id: str,
    target_id: str,
    source_value: str,
    target_value: str,
    observed_at: str | None,
) -> EvidenceRecordItem:
    if item is None:
        return EvidenceRecordItem(
            source_relationship_id=rel_id,
            text="",
            status="missing",
            observed_at=observed_at,
            issues=["Supporting evidence is missing (None)."],
        )

    observation_source: str | None = None
    artifact_ref: str | None = None
    item_observed_at = observed_at
    extra_meta: dict[str, Any] = {}

    if isinstance(item, str):
        text = item.strip()
        if not text:
            return EvidenceRecordItem(
                source_relationship_id=rel_id,
                text="",
                status="missing",
                observed_at=item_observed_at,
                issues=["Supporting evidence string is empty."],
            )
    elif isinstance(item, dict):
        raw_text = (
            item.get("summary")
            or item.get("text")
            or item.get("evidence")
            or item.get("description")
        )
        if raw_text is None:
            return EvidenceRecordItem(
                source_relationship_id=rel_id,
                text="",
                status="malformed",
                observed_at=item_observed_at,
                metadata={k: v for k, v in sorted(item.items()) if isinstance(k, str)},
                issues=["Structured evidence object is missing 'summary' or 'text' field."],
            )
        if not isinstance(raw_text, str):
            return EvidenceRecordItem(
                source_relationship_id=rel_id,
                text="",
                status="malformed",
                observed_at=item_observed_at,
                issues=[f"Evidence text must be a string, got {type(raw_text).__name__}."],
            )
        text = raw_text.strip()
        if not text:
            return EvidenceRecordItem(
                source_relationship_id=rel_id,
                text="",
                status="missing",
                observed_at=item_observed_at,
                issues=["Structured evidence summary is empty."],
            )
        if isinstance(item.get("observation_source"), str):
            observation_source = item["observation_source"].strip() or None
        if isinstance(item.get("artifact_ref"), str):
            artifact_ref = item["artifact_ref"].strip() or None
        if isinstance(item.get("observed_at"), str):
            item_observed_at = item["observed_at"].strip() or item_observed_at
        excluded = {"summary", "text", "evidence", "description", "observation_source", "artifact_ref", "observed_at"}
        extra_meta = {k: item[k] for k in sorted(item.keys()) if k not in excluded}
    else:
        return EvidenceRecordItem(
            source_relationship_id=rel_id,
            text="",
            status="malformed",
            observed_at=item_observed_at,
            issues=[f"Unsupported evidence type {type(item).__name__}; expected string, dict, or list."],
        )

    issues: list[str] = []
    text_lower = text.lower()
    if len(text) < _MIN_EVIDENCE_LEN:
        issues.append(f"Evidence text '{text}' is too short to verify.")

    if not _contains_entity_reference(text_lower, source_id, target_id, source_value, target_value):
        issues.append(
            f"Evidence does not reference connected entities '{source_value}' or '{target_value}'."
        )

    if _has_contradictory_relationship_claim(text_lower, rel_type):
        issues.append(
            f"Evidence wording references artifacts inconsistent with relationship type '{rel_type}'."
        )

    status: EvidenceStatus = "verified" if not issues else "inconsistent"
    return EvidenceRecordItem(
        source_relationship_id=rel_id,
        text=text,
        status=status,
        observation_source=observation_source,
        artifact_ref=artifact_ref,
        observed_at=item_observed_at,
        metadata=extra_meta,
        issues=issues,
    )


def validate_relationship_evidence(
    evidence_entries: list[tuple[str, Any, str | None]],
    *,
    rel_type: str,
    source_id: str,
    target_id: str,
    source_value: str,
    target_value: str,
) -> EvidenceValidationSummary:
    """Validate one or more evidence payloads for a relationship without fabricating data."""
    if not evidence_entries:
        return EvidenceValidationSummary(
            status="missing",
            is_valid=False,
            primary_text="",
            records=[],
            issues=["No evidence records attached to relationship."],
        )

    records: list[EvidenceRecordItem] = []
    seen_keys: set[tuple[str, str, str | None, str | None]] = set()

    for rel_id, raw_ev, observed_at in evidence_entries:
        items = raw_ev if isinstance(raw_ev, list) else [raw_ev]
        if isinstance(raw_ev, list) and len(raw_ev) == 0:
            records.append(
                EvidenceRecordItem(
                    source_relationship_id=rel_id,
                    text="",
                    status="missing",
                    observed_at=observed_at,
                    issues=["Supporting evidence list is empty."],
                )
            )
            continue

        for item in items:
            validated = _validate_single_evidence_item(
                item,
                rel_id=rel_id,
                rel_type=rel_type,
                source_id=source_id,
                target_id=target_id,
                source_value=source_value,
                target_value=target_value,
                observed_at=observed_at,
            )
            dedup_key = (
                validated.text,
                validated.status,
                validated.observation_source,
                validated.artifact_ref,
            )
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                records.append(validated)

    # Sort deterministically by (status priority, source_relationship_id, text)
    status_rank = {"verified": 0, "inconsistent": 1, "malformed": 2, "missing": 3}
    records.sort(key=lambda r: (status_rank[r.status], r.source_relationship_id, r.text))

    verified_texts = [r.text for r in records if r.status == "verified" and r.text]
    fallback_texts = [r.text for r in records if r.text]
    all_issues: list[str] = []
    for rec in records:
        for iss in rec.issues:
            if iss not in all_issues:
                all_issues.append(iss)

    if verified_texts:
        overall_status: EvidenceStatus = "verified"
        is_valid = True
        primary_text = " | ".join(verified_texts)
    else:
        statuses = {r.status for r in records}
        if "inconsistent" in statuses:
            overall_status = "inconsistent"
        elif "malformed" in statuses:
            overall_status = "malformed"
        else:
            overall_status = "missing"
        is_valid = False
        primary_text = " | ".join(fallback_texts)

    return EvidenceValidationSummary(
        status=overall_status,
        is_valid=is_valid,
        primary_text=primary_text,
        records=records,
        issues=all_issues,
    )


def build_relationship_explanation(
    *,
    source_value: str,
    source_type: str,
    target_value: str,
    target_type: str,
    rel_type: str,
    confidence_score: float,
    confidence_level: str,
    threshold_required: float,
    traversal_depth: int,
    evidence_summary: EvidenceValidationSummary,
    included: bool,
) -> str:
    """Build a factual explanation grounded strictly in graph attributes and evidence."""
    header = (
        f"{source_value} ({source_type}) and {target_value} ({target_type}) "
        f"are connected via '{rel_type}' with confidence {confidence_score:.2f} "
        f"({confidence_level})."
    )

    if evidence_summary.is_valid:
        evidence_clause = f"Supporting evidence: {evidence_summary.primary_text}."
    else:
        issue_detail = "; ".join(evidence_summary.issues) if evidence_summary.issues else "No verifiable evidence."
        evidence_clause = (
            f"Evidence status is '{evidence_summary.status}' (not verified): {issue_detail}"
        )

    if included:
        inclusion_clause = (
            f"Included at traversal depth {traversal_depth} because confidence "
            f"{confidence_score:.2f} meets the minimum threshold {threshold_required:.2f} "
            f"for '{rel_type}'."
        )
    else:
        inclusion_clause = (
            f"Excluded from expansion at traversal depth {traversal_depth} because "
            f"confidence {confidence_score:.2f} does not meet the minimum threshold "
            f"{threshold_required:.2f} for '{rel_type}'."
        )

    return f"{header} {evidence_clause} {inclusion_clause}"
