"""Relationship confidence and pivot-traversal policy for the Pivot Engine."""

from __future__ import annotations

from typing import TypedDict


class RelationshipPolicyRule(TypedDict):
    """Policy rule governing confidence and graph traversal for a relationship type."""

    confidence: str
    score: float
    pivot: bool
    strong: bool
    description: str


POLICY: dict[str, RelationshipPolicyRule] = {
    "uses_certificate": {
        "confidence": "high",
        "score": 0.90,
        "pivot": True,
        "strong": True,
        "description": "Domain serves an exact matching TLS/SSL certificate fingerprint.",
    },
    "uses_phishing_kit": {
        "confidence": "high",
        "score": 0.85,
        "pivot": True,
        "strong": True,
        "description": "Domain deploys a matching website template or phishing kit signature.",
    },
    "contains_tracking_id": {
        "confidence": "high",
        "score": 0.88,
        "pivot": True,
        "strong": True,
        "description": "Domain embeds an analytics or tracking identifier.",
    },
    "references_upi": {
        "confidence": "high",
        "score": 0.92,
        "pivot": True,
        "strong": True,
        "description": "Domain payment flow references a synthetic UPI identifier.",
    },
    "references_phone": {
        "confidence": "high",
        "score": 0.84,
        "pivot": True,
        "strong": True,
        "description": "Domain displays a synthetic contact phone number.",
    },
    "references_email": {
        "confidence": "medium",
        "score": 0.75,
        "pivot": True,
        "strong": True,
        "description": "Domain displays a synthetic contact email address.",
    },
    "hosted_on_ip": {
        "confidence": "low",
        "score": 0.30,
        "pivot": False,
        "strong": False,
        "description": "Domain resolves to a hosting IP (1-hop context only; do not pivot outward).",
    },
    "hosted_by_provider": {
        "confidence": "very_low",
        "score": 0.15,
        "pivot": False,
        "strong": False,
        "description": "Domain uses a shared hosting provider (1-hop context only).",
    },
}

STRONG_RELATIONSHIP_TYPES: frozenset[str] = frozenset(
    rel_type for rel_type, rule in POLICY.items() if rule["strong"]
)

WEAK_RELATIONSHIP_TYPES: frozenset[str] = frozenset(
    rel_type for rel_type, rule in POLICY.items() if not rule["pivot"]
)
