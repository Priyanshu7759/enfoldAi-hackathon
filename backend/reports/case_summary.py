"""Case File section builders (Sections A-E, G, H) and Pivot output normalizer.

All text is strictly grounded in synthetic dataset records, uses hedged
non-attributable language, and treats all input/metadata strings as untrusted data.
Never accesses ``evaluation/answer_key.json``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional

from backend.models.schemas import (
    ConfidenceLevel,
    EvidenceTableRow,
    ExecutiveSummarySection,
    GraphEdge,
    GraphNode,
    IndicatorCategory,
    InvestigationGraph,
    InvestigationGraphSection,
    InvestigationOverviewSection,
    InvestigationResponse,
    LimitationsAndConfidenceSection,
    RecommendedActionItem,
    RelationshipAnalysisSection,
    RelationshipChainStep,
    RelationshipType,
    TimelineEvent,
)
from backend.reports.evidence_contract import (
    ACTION_EVIDENCE_RULES,
    DEFAULT_POLICY_SCORES,
    NormalizedEvidenceIndicator,
    NormalizedEvidenceRelationship,
    WEAK_CONTEXT_REL_TYPES,
)
from backend.reports.timeline_generator import MISSING_DATE_LABEL

CONFIDENCE_RANK: Dict[ConfidenceLevel, int] = {
    ConfidenceLevel.HIGH: 4,
    ConfidenceLevel.MEDIUM: 3,
    ConfidenceLevel.LOW: 2,
    ConfidenceLevel.VERY_LOW: 1,
}

CATEGORY_LEGEND: Dict[str, str] = {
    IndicatorCategory.DOMAIN.value: "Website Domain (#2563EB Blue)",
    IndicatorCategory.UPI_ID.value: "Synthetic UPI Payment ID (#059669 Emerald)",
    IndicatorCategory.PHONE_NUMBER.value: "Contact Phone Number (#D97706 Amber)",
    IndicatorCategory.SSL_CERTIFICATE.value: "SSL/TLS Certificate (#7C3AED Violet)",
    IndicatorCategory.PHISHING_KIT.value: "Phishing Kit / Template (#DC2626 Red)",
    IndicatorCategory.TRACKING_ID.value: "Analytics / Tracking ID (#0891B2 Cyan)",
    IndicatorCategory.EMAIL.value: "Contact Email Address (#EA580C Orange)",
    IndicatorCategory.IP_ADDRESS.value: "Hosting IP Address - Contextual (#64748B Slate)",
    IndicatorCategory.HOSTING_PROVIDER.value: "Hosting Provider - Contextual (#94A3B8 Light Slate)",
}

RELATIONSHIP_PLAIN_TEMPLATES: Dict[RelationshipType, str] = {
    RelationshipType.USES_CERTIFICATE: (
        "{src} presents the SSL/TLS certificate {tgt}, a strong technical fingerprint "
        "indicating potential shared server or operator configuration."
    ),
    RelationshipType.USES_PHISHING_KIT: (
        "{src} deploys website template/phishing kit {tgt}; shared templates suggest "
        "common tooling, though generic kits can occasionally be reused across separate operations."
    ),
    RelationshipType.CONTAINS_TRACKING_ID: (
        "{src} embeds analytics/tracking identifier {tgt}, which can link websites managed "
        "under the same tracking account (unless it is a widely shared generic tag)."
    ),
    RelationshipType.REFERENCES_UPI: (
        "{src} directs payment requests to synthetic UPI identifier {tgt}, providing a "
        "strong financial infrastructure correlation."
    ),
    RelationshipType.REFERENCES_PHONE: (
        "{src} displays contact phone placeholder {tgt} as a customer/support channel."
    ),
    RelationshipType.REFERENCES_EMAIL: (
        "{src} lists contact email address {tgt} on its portal."
    ),
    RelationshipType.HOSTED_ON_IP: (
        "{src} resolves to hosting IP {tgt}. Shared IP hosting is weak contextual evidence "
        "and does not establish common ownership on its own."
    ),
    RelationshipType.USES_HOSTING_PROVIDER: (
        "{src} uses commercial hosting provider {tgt}. Shared providers host many unrelated "
        "legitimate and suspicious sites and carry very low attribution confidence."
    ),
}


@dataclass
class NormalizedInvestigationBundle:
    """Unified investigation payload consumed by all Case File section builders."""

    investigation_id: str
    investigated_at: datetime
    seed_indicator: NormalizedEvidenceIndicator
    indicators: List[NormalizedEvidenceIndicator]
    relationships: List[NormalizedEvidenceRelationship]
    graph: InvestigationGraph
    chain_steps: List[RelationshipChainStep]
    expansion_boundaries: List[str] = field(default_factory=list)


def _norm_category(raw: Any) -> IndicatorCategory:
    text = str(raw or "domain").strip().lower()
    aliases = {
        "ip": IndicatorCategory.IP_ADDRESS,
        "ip_address": IndicatorCategory.IP_ADDRESS,
        "upi": IndicatorCategory.UPI_ID,
        "upi_id": IndicatorCategory.UPI_ID,
        "phone": IndicatorCategory.PHONE_NUMBER,
        "phone_number": IndicatorCategory.PHONE_NUMBER,
        "certificate": IndicatorCategory.SSL_CERTIFICATE,
        "ssl_cert": IndicatorCategory.SSL_CERTIFICATE,
        "ssl_certificate": IndicatorCategory.SSL_CERTIFICATE,
        "provider": IndicatorCategory.HOSTING_PROVIDER,
        "hosting_provider": IndicatorCategory.HOSTING_PROVIDER,
        "domain": IndicatorCategory.DOMAIN,
        "tracking_id": IndicatorCategory.TRACKING_ID,
        "phishing_kit": IndicatorCategory.PHISHING_KIT,
        "email": IndicatorCategory.EMAIL,
    }
    return aliases.get(text, IndicatorCategory.DOMAIN)


def _norm_rel_type(raw: Any) -> RelationshipType:
    text = str(raw or "uses_certificate").strip().lower()
    if text == "hosted_by_provider":
        return RelationshipType.USES_HOSTING_PROVIDER
    try:
        return RelationshipType(text)
    except ValueError:
        return RelationshipType.USES_CERTIFICATE


def _norm_confidence(raw: Any) -> ConfidenceLevel:
    text = str(raw or "low").strip().lower().replace(" ", "_")
    mapping = {
        "high": ConfidenceLevel.HIGH,
        "medium": ConfidenceLevel.MEDIUM,
        "low": ConfidenceLevel.LOW,
        "very_low": ConfidenceLevel.VERY_LOW,
    }
    return mapping.get(text, ConfidenceLevel.LOW)


def _sanitize_untrusted_text(raw: Optional[str], max_len: int = 300) -> Optional[str]:
    """Strip control characters and truncate untrusted user/dataset strings safely."""
    if not raw:
        return None
    cleaned = " ".join(str(raw).split())
    return cleaned[:max_len] if cleaned else None


def _plain_reason(
    rel_type: RelationshipType,
    src_val: str,
    tgt_val: str,
    explicit_explanation: Optional[str] = None,
) -> str:
    if explicit_explanation and explicit_explanation.strip():
        return explicit_explanation.strip()
    template = RELATIONSHIP_PLAIN_TEMPLATES.get(
        rel_type, "{src} has a documented '{rel}' relationship with {tgt}."
    )
    return template.format(src=src_val, tgt=tgt_val, rel=rel_type.value.replace("_", " "))


def _max_confidence(a: ConfidenceLevel, b: ConfidenceLevel) -> ConfidenceLevel:
    return a if CONFIDENCE_RANK.get(a, 0) >= CONFIDENCE_RANK.get(b, 0) else b


def _normalize_from_investigation_response(inv: InvestigationResponse) -> NormalizedInvestigationBundle:
    """Convert Lakshya InvestigationResponse directly into NormalizedInvestigationBundle."""
    all_raw = [inv.seed_indicator] + [
        ind for ind in inv.discovered_indicators if ind.id != inv.seed_indicator.id
    ]
    indicators: List[NormalizedEvidenceIndicator] = []
    for item in all_raw:
        role = "seed" if item.is_seed else (
            "weak_context"
            if item.max_path_confidence in (ConfidenceLevel.LOW, ConfidenceLevel.VERY_LOW)
            else ("strong_pivot" if item.max_path_confidence == ConfidenceLevel.HIGH else "corroborating")
        )
        indicators.append(
            NormalizedEvidenceIndicator(
                id=item.id,
                category=item.category,
                value=item.value,
                first_seen=item.first_seen,
                last_seen=item.last_seen,
                hop_distance=item.hop_distance,
                is_seed=item.is_seed,
                highest_confidence=item.max_path_confidence,
                connection_role=role,
                metadata=dict(item.metadata),
            )
        )

    relationships: List[NormalizedEvidenceRelationship] = []
    chain_steps: List[RelationshipChainStep] = []
    for idx, rel in enumerate(inv.relationships, start=1):
        is_weak = not rel.pivot_followed or rel.relationship_type.value in WEAK_CONTEXT_REL_TYPES
        reason = _plain_reason(rel.relationship_type, rel.source_value, rel.target_value, rel.explanation)
        relationships.append(
            NormalizedEvidenceRelationship(
                id=rel.id,
                source_id=rel.source_id,
                target_id=rel.target_id,
                source_value=rel.source_value,
                target_value=rel.target_value,
                source_category=rel.source_category,
                target_category=rel.target_category,
                relationship_type=rel.relationship_type,
                confidence_level=rel.confidence_level,
                confidence_score=rel.confidence_score,
                is_weak_context=is_weak,
                pivot_followed=rel.pivot_followed,
                evidence=rel.evidence,
                plain_language_reason=reason,
                observed_at=rel.observed_at,
            )
        )
        if not is_weak:
            chain_steps.append(
                RelationshipChainStep(
                    step_number=idx,
                    from_indicator=rel.source_value,
                    from_category=rel.source_category,
                    relationship_type=rel.relationship_type,
                    to_indicator=rel.target_value,
                    to_category=rel.target_category,
                    confidence_level=rel.confidence_level,
                    plain_language_explanation=reason,
                    evidence=rel.evidence,
                )
            )

    return NormalizedInvestigationBundle(
        investigation_id=inv.investigation_id,
        investigated_at=inv.investigated_at,
        seed_indicator=indicators[0],
        indicators=indicators,
        relationships=relationships,
        graph=inv.graph,
        chain_steps=chain_steps,
        expansion_boundaries=list(inv.expansion_boundaries),
    )


def normalize_investigation_input(
    raw_investigation: InvestigationResponse | Mapping[str, Any] | Any,
    world_lookup: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> NormalizedInvestigationBundle:
    """Normalize InvestigationResponse, Naman InvestigationResult, or Priyanshu dict."""
    if isinstance(raw_investigation, InvestigationResponse):
        return _normalize_from_investigation_response(raw_investigation)

    if hasattr(raw_investigation, "to_dict") and callable(raw_investigation.to_dict):
        data: Mapping[str, Any] = raw_investigation.to_dict()
    elif isinstance(raw_investigation, Mapping):
        data = raw_investigation
    else:
        raise TypeError("Unsupported investigation object passed to Case File builder")

    # Detect schema family (Naman InvestigationResult vs Priyanshu/Lakshya dict)
    if "matched_nodes" in data or "discovered_entities" in data:
        return _normalize_naman_result(data, world_lookup=world_lookup)
    return _normalize_generic_dict(data)


def _normalize_naman_result(
    data: Mapping[str, Any],
    world_lookup: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> NormalizedInvestigationBundle:
    """Adapt Naman's Pivot Engine InvestigationResult.to_dict() and fill missing explanations."""
    world_idx = dict(world_lookup or {})
    matched = data.get("matched_nodes", [])
    seed_raw = matched[0] if matched else {
        "id": "IND-SEED",
        "type": "domain",
        "value": data.get("starting_indicator", "unknown.example"),
        "first_seen": None,
        "metadata": {},
    }
    seed_cat = _norm_category(seed_raw.get("type"))
    seed_ind = NormalizedEvidenceIndicator(
        id=seed_raw["id"],
        category=seed_cat,
        value=seed_raw["value"],
        first_seen=seed_raw.get("first_seen"),
        last_seen=seed_raw.get("last_seen"),
        hop_distance=0,
        is_seed=True,
        highest_confidence=ConfidenceLevel.HIGH,
        connection_role="seed",
        metadata=dict(seed_raw.get("metadata") or {}),
    )

    ind_map: Dict[str, NormalizedEvidenceIndicator] = {seed_ind.id: seed_ind}
    for ent in data.get("discovered_entities", []):
        path = ent.get("investigation_path") or []
        best_conf = ConfidenceLevel.HIGH
        if path:
            scores = [float(step.get("confidence_score", 0.85)) for step in path]
            min_path_score = min(scores)
            best_conf = (
                ConfidenceLevel.HIGH
                if min_path_score >= 0.80
                else (ConfidenceLevel.MEDIUM if min_path_score >= 0.55 else ConfidenceLevel.LOW)
            )
        ind_map[ent["id"]] = NormalizedEvidenceIndicator(
            id=ent["id"],
            category=_norm_category(ent.get("type")),
            value=ent["value"],
            first_seen=ent.get("first_seen"),
            last_seen=ent.get("last_seen"),
            hop_distance=int(ent.get("traversal_depth", 1)),
            is_seed=False,
            highest_confidence=best_conf,
            connection_role="strong_pivot" if best_conf == ConfidenceLevel.HIGH else "corroborating",
            metadata=dict(ent.get("metadata") or {}),
        )

    relationships: List[NormalizedEvidenceRelationship] = []
    seen_rel_ids: set[str] = set()
    boundaries: List[str] = list(data.get("warnings") or [])

    def _add_rel(raw_rel: Mapping[str, Any], pivot_followed: bool) -> None:
        rel_id = str(raw_rel.get("id") or "")
        if rel_id and rel_id in seen_rel_ids:
            return
        if rel_id:
            seen_rel_ids.add(rel_id)
        raw_type = str(raw_rel.get("type") or raw_rel.get("relationship_type") or "")
        rtype = _norm_rel_type(raw_type)
        conf_lvl = _norm_confidence(raw_rel.get("confidence"))
        score = float(raw_rel.get("confidence_score", DEFAULT_POLICY_SCORES.get(raw_type, 0.5)))
        src_id = raw_rel["source"]
        tgt_id = raw_rel["target"]

        # Reconstruct missing 1-hop weak-context node (e.g. IP or provider) from world_lookup
        for nid, nval, ntype_hint in (
            (src_id, raw_rel.get("source_value", src_id), raw_rel.get("source_type")),
            (tgt_id, raw_rel.get("target_value", tgt_id), raw_rel.get("target_type")),
        ):
            if nid not in ind_map:
                wrec = world_idx.get(nid, {})
                inferred_cat = (
                    _norm_category(wrec.get("type") or wrec.get("category"))
                    if wrec
                    else (
                        _norm_category(ntype_hint)
                        if ntype_hint
                        else (
                            IndicatorCategory.IP_ADDRESS
                            if rtype == RelationshipType.HOSTED_ON_IP
                            else (
                                IndicatorCategory.HOSTING_PROVIDER
                                if rtype == RelationshipType.USES_HOSTING_PROVIDER
                                else IndicatorCategory.DOMAIN
                            )
                        )
                    )
                )
                ind_map[nid] = NormalizedEvidenceIndicator(
                    id=nid,
                    category=inferred_cat,
                    value=wrec.get("value", nval),
                    first_seen=wrec.get("first_seen"),
                    last_seen=wrec.get("last_seen"),
                    hop_distance=int(raw_rel.get("traversal_depth", 1)),
                    is_seed=False,
                    highest_confidence=conf_lvl,
                    connection_role="weak_context",
                    metadata=dict(wrec.get("metadata") or {}),
                )

        src_node = ind_map[src_id]
        tgt_node = ind_map[tgt_id]
        is_weak = (not pivot_followed) or (raw_type in WEAK_CONTEXT_REL_TYPES)
        ev_text = str(raw_rel.get("evidence") or "")
        reason = _plain_reason(rtype, src_node.value, tgt_node.value)
        relationships.append(
            NormalizedEvidenceRelationship(
                id=raw_rel["id"],
                source_id=src_id,
                target_id=tgt_id,
                source_value=src_node.value,
                target_value=tgt_node.value,
                source_category=src_node.category,
                target_category=tgt_node.category,
                relationship_type=rtype,
                confidence_level=conf_lvl,
                confidence_score=score,
                is_weak_context=is_weak,
                pivot_followed=pivot_followed,
                evidence=ev_text,
                plain_language_reason=reason,
                observed_at=raw_rel.get("observed_at"),
            )
        )

    for rel in data.get("discovered_relationships", []):
        _add_rel(rel, pivot_followed=True)

    rejected = data.get("rejected_relationships", [])
    for rej in rejected:
        _add_rel(rej, pivot_followed=False)

    if rejected and not boundaries:
        weak_ips = sorted({r.get("target_value", "") for r in rejected if r.get("type") == "hosted_on_ip"})
        weak_provs = sorted({r.get("target_value", "") for r in rejected if r.get("type") in ("hosted_by_provider", "uses_hosting_provider")})
        if weak_ips:
            boundaries.append(
                f"Stopped pivot expansion at {len(weak_ips)} shared hosting IP(s) ({', '.join(weak_ips[:5])}): "
                "shared IP hosting is contextual only and does not establish common campaign ownership."
            )
        if weak_provs:
            boundaries.append(
                f"Stopped pivot expansion at {len(weak_provs)} hosting provider(s) ({', '.join(weak_provs[:5])}): "
                "commercial hosting providers serve unrelated legitimate and suspicious sites."
            )

    # Flag high-fan-out tracking tags if present in the result
    tag_degree: Counter[str] = Counter()
    for rel in relationships:
        if rel.relationship_type == RelationshipType.CONTAINS_TRACKING_ID:
            tag_degree[rel.target_value] += 1
    for tag_val, deg in tag_degree.items():
        if deg >= 5:
            boundaries.append(
                f"Caution: tracking identifier '{tag_val}' appears across {deg} edges in this subgraph; "
                "verify whether it is a generic third-party analytics tag before attributing all connected sites."
            )

    graph_nodes = [
        GraphNode(
            id=ind.id,
            label=ind.value,
            category=ind.category,
            is_seed=ind.is_seed,
            hop_distance=ind.hop_distance,
            confidence_level=ind.highest_confidence,
            metadata=ind.metadata,
        )
        for ind in ind_map.values()
    ]
    graph_edges = [
        GraphEdge(
            id=rel.id,
            source=rel.source_id,
            target=rel.target_id,
            relationship_type=rel.relationship_type,
            confidence_level=rel.confidence_level,
            confidence_score=rel.confidence_score,
            pivot_followed=rel.pivot_followed,
            label=f"{rel.relationship_type.value} ({rel.confidence_level.value})",
            evidence=rel.evidence,
        )
        for rel in relationships
    ]

    chain_steps: List[RelationshipChainStep] = []
    step_num = 1
    for rel in relationships:
        if not rel.is_weak_context:
            chain_steps.append(
                RelationshipChainStep(
                    step_number=step_num,
                    from_indicator=rel.source_value,
                    from_category=rel.source_category,
                    relationship_type=rel.relationship_type,
                    to_indicator=rel.target_value,
                    to_category=rel.target_category,
                    confidence_level=rel.confidence_level,
                    plain_language_explanation=rel.plain_language_reason,
                    evidence=rel.evidence,
                )
            )
            step_num += 1

    inv_id = str(data.get("investigation_id") or f"INV-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}")
    inv_at_raw = data.get("created_at") or data.get("investigated_at")
    inv_at = (
        datetime.fromisoformat(str(inv_at_raw).replace("Z", "+00:00"))
        if inv_at_raw
        else datetime.now(timezone.utc)
    )

    return NormalizedInvestigationBundle(
        investigation_id=inv_id,
        investigated_at=inv_at,
        seed_indicator=seed_ind,
        indicators=list(ind_map.values()),
        relationships=relationships,
        graph=InvestigationGraph(nodes=graph_nodes, edges=graph_edges),
        chain_steps=chain_steps,
        expansion_boundaries=boundaries,
    )


def _normalize_generic_dict(data: Mapping[str, Any]) -> NormalizedInvestigationBundle:
    """Adapt dict payloads shaped like Lakshya InvestigationResponse or Priyanshu InvestigateResponse."""
    seed_raw = data["seed_indicator"]
    seed_cat = _norm_category(seed_raw.get("category") or seed_raw.get("type"))
    seed_ind = NormalizedEvidenceIndicator(
        id=seed_raw["id"],
        category=seed_cat,
        value=seed_raw["value"],
        first_seen=seed_raw.get("first_seen"),
        last_seen=seed_raw.get("last_seen"),
        hop_distance=0,
        is_seed=True,
        highest_confidence=_norm_confidence(
            seed_raw.get("max_path_confidence") or seed_raw.get("attribution_strength") or "High"
        ),
        connection_role="seed",
        metadata=dict(seed_raw.get("metadata") or {}),
    )
    ind_map: Dict[str, NormalizedEvidenceIndicator] = {seed_ind.id: seed_ind}
    for item in data.get("discovered_indicators", []):
        conf = _norm_confidence(
            item.get("max_path_confidence") or item.get("attribution_strength") or "High"
        )
        is_ctx = bool(item.get("is_contextual_only", False)) or conf in (
            ConfidenceLevel.LOW,
            ConfidenceLevel.VERY_LOW,
        )
        role = "seed" if item["id"] == seed_ind.id else (
            "weak_context" if is_ctx else ("strong_pivot" if conf == ConfidenceLevel.HIGH else "corroborating")
        )
        ind_map[item["id"]] = NormalizedEvidenceIndicator(
            id=item["id"],
            category=_norm_category(item.get("category") or item.get("type")),
            value=item["value"],
            first_seen=item.get("first_seen"),
            last_seen=item.get("last_seen"),
            hop_distance=int(item.get("hop_distance", 1)),
            is_seed=(item["id"] == seed_ind.id),
            highest_confidence=conf,
            connection_role=role,
            metadata=dict(item.get("metadata") or {}),
        )

    relationships: List[NormalizedEvidenceRelationship] = []
    seen_rel_ids: set[str] = set()
    chain_steps: List[RelationshipChainStep] = []
    for idx, rel in enumerate(data.get("relationships", []), start=1):
        rel_id = str(rel.get("id") or f"REL-{idx}")
        if rel_id in seen_rel_ids:
            continue
        seen_rel_ids.add(rel_id)
        src_id = rel.get("source_id") or rel.get("source")
        tgt_id = rel.get("target_id") or rel.get("target")
        src_ind = ind_map.get(src_id, seed_ind)
        tgt_ind = ind_map.get(tgt_id, seed_ind)
        rtype = _norm_rel_type(rel.get("relationship_type") or rel.get("type"))
        conf = _norm_confidence(rel.get("confidence_level") or rel.get("confidence"))
        score = float(rel.get("confidence_score", DEFAULT_POLICY_SCORES.get(rtype.value, 0.5)))
        is_weak = bool(rel.get("is_weak_context", False)) or (rtype.value in WEAK_CONTEXT_REL_TYPES)
        pivot_followed = bool(rel.get("pivot_followed", not is_weak))
        reason = _plain_reason(rtype, src_ind.value, tgt_ind.value, rel.get("explanation"))
        relationships.append(
            NormalizedEvidenceRelationship(
                id=rel["id"],
                source_id=src_id,
                target_id=tgt_id,
                source_value=rel.get("source_value", src_ind.value),
                target_value=rel.get("target_value", tgt_ind.value),
                source_category=_norm_category(rel.get("source_category") or src_ind.category.value),
                target_category=_norm_category(rel.get("target_category") or tgt_ind.category.value),
                relationship_type=rtype,
                confidence_level=conf,
                confidence_score=score,
                is_weak_context=is_weak,
                pivot_followed=pivot_followed,
                evidence=str(rel.get("evidence", "")),
                plain_language_reason=reason,
                observed_at=rel.get("observed_at"),
            )
        )
        if not is_weak:
            chain_steps.append(
                RelationshipChainStep(
                    step_number=idx,
                    from_indicator=src_ind.value,
                    from_category=src_ind.category,
                    relationship_type=rtype,
                    to_indicator=tgt_ind.value,
                    to_category=tgt_ind.category,
                    confidence_level=conf,
                    plain_language_explanation=reason,
                    evidence=str(rel.get("evidence", "")),
                )
            )

    graph_nodes = [
        GraphNode(
            id=ind.id,
            label=ind.value,
            category=ind.category,
            is_seed=ind.is_seed,
            hop_distance=ind.hop_distance,
            confidence_level=ind.highest_confidence,
            metadata=ind.metadata,
        )
        for ind in ind_map.values()
    ]
    graph_edges = [
        GraphEdge(
            id=rel.id,
            source=rel.source_id,
            target=rel.target_id,
            relationship_type=rel.relationship_type,
            confidence_level=rel.confidence_level,
            confidence_score=rel.confidence_score,
            pivot_followed=rel.pivot_followed,
            label=f"{rel.relationship_type.value} ({rel.confidence_level.value})",
            evidence=rel.evidence,
        )
        for rel in relationships
    ]
    inv_at_raw = data.get("investigated_at") or data.get("created_at")
    inv_at = (
        datetime.fromisoformat(str(inv_at_raw).replace("Z", "+00:00"))
        if inv_at_raw
        else datetime.now(timezone.utc)
    )
    return NormalizedInvestigationBundle(
        investigation_id=str(data.get("investigation_id", "INV-UNKNOWN")),
        investigated_at=inv_at,
        seed_indicator=seed_ind,
        indicators=list(ind_map.values()),
        relationships=relationships,
        graph=InvestigationGraph(nodes=graph_nodes, edges=graph_edges),
        chain_steps=chain_steps,
        expansion_boundaries=list(data.get("expansion_boundaries") or data.get("warnings") or []),
    )


# ---------------------------------------------------------------------------
# Section Builders (A, B, C, D, E, G, H)
# ---------------------------------------------------------------------------


def build_executive_summary(bundle: NormalizedInvestigationBundle) -> ExecutiveSummarySection:
    """Section A: Non-technical plain-language executive summary."""
    seed = bundle.seed_indicator
    non_seed_strong_domains = [
        ind for ind in bundle.indicators
        if ind.category == IndicatorCategory.DOMAIN
        and ind.id != seed.id
        and ind.connection_role != "weak_context"
    ]
    upis = [i for i in bundle.indicators if i.category == IndicatorCategory.UPI_ID]
    phones = [i for i in bundle.indicators if i.category == IndicatorCategory.PHONE_NUMBER]
    fingerprints = [
        i for i in bundle.indicators
        if i.category in (
            IndicatorCategory.SSL_CERTIFICATE,
            IndicatorCategory.PHISHING_KIT,
            IndicatorCategory.TRACKING_ID,
        )
        and i.connection_role != "weak_context"
    ]
    strong_rels = [r for r in bundle.relationships if not r.is_weak_context]
    weak_rels = [r for r in bundle.relationships if r.is_weak_context]

    seed_brand = _sanitize_untrusted_text(
        seed.metadata.get("claimed_brand") or seed.metadata.get("brand"), max_len=120
    )
    seed_desc = (
        f"Starting {seed.category.value.replace('_', ' ')} indicator '{seed.value}'"
        + (f" (claiming association with '{seed_brand}')" if seed_brand else "")
        + "."
    )

    parts = [
        f"Automated infrastructure pivoting from suspicious {seed.category.value.replace('_', ' ')} "
        f"'{seed.value}' identified {len(bundle.indicators)} total indicator(s) across "
        f"{len(bundle.relationships)} documented relationship(s)."
    ]
    if non_seed_strong_domains:
        preview = ", ".join(d.value for d in non_seed_strong_domains[:4])
        extra = f" (and {len(non_seed_strong_domains) - 4} more)" if len(non_seed_strong_domains) > 4 else ""
        parts.append(
            f"High-confidence technical artifacts connect this indicator to {len(non_seed_strong_domains)} "
            f"additional potentially related domain(s): {preview}{extra}."
        )
    if upis or phones:
        parts.append(
            f"The connected infrastructure also references {len(upis)} synthetic UPI payment ID(s) "
            f"and {len(phones)} contact phone placeholder(s)."
        )
    if weak_rels:
        parts.append(
            f"{len(weak_rels)} shared hosting IP or provider overlap(s) were recorded strictly as "
            "contextual infrastructure and did not trigger further expansion."
        )

    overall_assessment = (
        "Strong technical matches (certificates, website templates, tracking tags, and/or payment IDs) "
        "suggest these suspicious assets are likely associated with a coordinated infrastructure cluster."
        if len(strong_rels) >= 2 and (non_seed_strong_domains or upis)
        else "Limited technical connections were observed; findings should be treated as preliminary investigative leads."
    )
    limitation_note = (
        "Technical overlaps show infrastructure correlation only; shared hosting does not prove common ownership, "
        "and this report does not identify any real individuals."
    )

    return ExecutiveSummarySection(
        headline=f"Infrastructure Investigation Summary for {seed.value}",
        plain_language_summary=" ".join(parts),
        seed_description=seed_desc,
        key_fingerprints_found=[f"{f.category.value}: {f.value}" for f in fingerprints[:10]],
        overall_assessment=overall_assessment,
        key_limitation_note=limitation_note,
    )


def build_investigation_overview(
    bundle: NormalizedInvestigationBundle,
    case_id: str,
    generated_at: datetime,
    investigator_note: Optional[str] = None,
) -> InvestigationOverviewSection:
    """Section B: Investigation overview and category metrics."""
    cat_counts = Counter(ind.category.value for ind in bundle.indicators)
    strong_rels = [r for r in bundle.relationships if not r.is_weak_context]
    overall_conf = ConfidenceLevel.LOW
    for rel in strong_rels:
        overall_conf = _max_confidence(overall_conf, rel.confidence_level)

    return InvestigationOverviewSection(
        case_id=case_id,
        investigation_id=bundle.investigation_id,
        seed_indicator=bundle.seed_indicator.value,
        seed_category=bundle.seed_indicator.category,
        investigation_datetime=generated_at,
        total_discovered_indicators=len(bundle.indicators),
        total_discovered_relationships=len(bundle.relationships),
        infrastructure_categories=dict(sorted(cat_counts.items())),
        overall_confidence=overall_conf,
        investigator_note=_sanitize_untrusted_text(investigator_note),
    )


def build_evidence_table(bundle: NormalizedInvestigationBundle) -> List[EvidenceTableRow]:
    """Section C: Traceable indicator/relationship evidence table."""
    ind_map = {ind.id: ind for ind in bundle.indicators}
    seed_id = bundle.seed_indicator.id
    rows: List[EvidenceTableRow] = []

    for rel in bundle.relationships:
        focus_id = rel.target_id if rel.source_id == seed_id else (
            rel.source_id if rel.target_id == seed_id else rel.target_id
        )
        focus_ind = ind_map.get(focus_id, bundle.seed_indicator)
        classification = (
            "Weak Contextual Overlap"
            if rel.is_weak_context
            else (
                "Strong Technical Match"
                if rel.confidence_level == ConfidenceLevel.HIGH
                else "Corroborating Match"
            )
        )
        rows.append(
            EvidenceTableRow(
                indicator_id=focus_ind.id,
                indicator_value=f"{rel.source_value} -> {rel.target_value}",
                category=focus_ind.category,
                relationship_type=rel.relationship_type,
                evidence_summary=rel.evidence,
                supporting_relationship_id=rel.id,
                confidence_level=rel.confidence_level,
                confidence_score=rel.confidence_score,
                is_weak_context=rel.is_weak_context,
                classification=classification,
            )
        )

    rows.sort(key=lambda r: (r.is_weak_context, -r.confidence_score, r.supporting_relationship_id))
    return rows


def build_relationship_analysis(bundle: NormalizedInvestigationBundle) -> RelationshipAnalysisSection:
    """Section D: Plain-language narrative explaining relationship chains and weak boundaries."""
    strong_count = len(bundle.chain_steps)
    weak_rels = [r for r in bundle.relationships if r.is_weak_context]

    if strong_count:
        narrative = (
            f"Starting from '{bundle.seed_indicator.value}', the Pivot Engine followed {strong_count} "
            "high/medium-confidence technical relationship(s) across shared certificates, phishing kits, "
            "tracking tags, and payment/contact identifiers."
        )
    else:
        narrative = (
            f"Starting from '{bundle.seed_indicator.value}', no multi-hop high-confidence pivot chains "
            "were observed beyond direct contextual records."
        )

    if weak_rels:
        weak_summary = (
            f"{len(weak_rels)} weak contextual link(s) (shared hosting IP or hosting provider) "
            "were retained for reference without pivoting outward into co-hosted third-party websites."
        )
    else:
        weak_summary = "No weak hosting IP or hosting provider overlaps were attached to this subgraph."

    if bundle.expansion_boundaries:
        weak_summary += " " + " ".join(bundle.expansion_boundaries)

    return RelationshipAnalysisSection(
        narrative=narrative,
        pivot_chains=bundle.chain_steps,
        weak_contextual_links_summary=weak_summary,
    )


def build_investigation_graph_section(bundle: NormalizedInvestigationBundle) -> InvestigationGraphSection:
    """Section E: Visual graph payload and legend."""
    return InvestigationGraphSection(
        graph=bundle.graph,
        category_legend=dict(CATEGORY_LEGEND),
        visual_caption=(
            "Solid lines indicate strong/corroborating technical pivots traversed during investigation; "
            "dashed lines indicate low-confidence hosting context where expansion stopped."
        ),
    )


def build_recommended_actions(bundle: NormalizedInvestigationBundle) -> List[RecommendedActionItem]:
    """Section G: Evidence-backed recommended actions (never fabricated)."""
    by_cat: Dict[IndicatorCategory, List[NormalizedEvidenceIndicator]] = {}
    for ind in bundle.indicators:
        by_cat.setdefault(ind.category, []).append(ind)

    actions: List[RecommendedActionItem] = []

    def _add_action(cat_key: str, inds: List[NormalizedEvidenceIndicator], basis: str) -> None:
        if not inds:
            return
        rule = ACTION_EVIDENCE_RULES[cat_key]
        actions.append(
            RecommendedActionItem(
                action_id=f"ACT-{len(actions) + 1:02d}",
                finding_basis=basis,
                recommended_action=rule["action"],
                suggested_recipient=rule["recipient"],
                priority=rule["priority"],
                supporting_indicator_ids=[i.id for i in inds],
            )
        )

    upis = by_cat.get(IndicatorCategory.UPI_ID, [])
    if upis:
        _add_action(
            "upi_id",
            upis,
            f"Observed {len(upis)} synthetic UPI payment identifier(s): {', '.join(u.value for u in upis[:4])}.",
        )

    suspicious_domains = [
        d for d in by_cat.get(IndicatorCategory.DOMAIN, [])
        if d.connection_role != "weak_context"
    ]
    if suspicious_domains:
        _add_action(
            "domain",
            suspicious_domains,
            f"Identified {len(suspicious_domains)} potentially related suspicious domain(s) linked via technical artifacts.",
        )

    kits = by_cat.get(IndicatorCategory.PHISHING_KIT, [])
    if kits:
        _add_action(
            "phishing_kit",
            kits,
            f"Detected {len(kits)} reusable phishing kit signature(s) ({', '.join(k.value for k in kits[:3])}).",
        )

    phones = by_cat.get(IndicatorCategory.PHONE_NUMBER, [])
    if phones:
        _add_action(
            "phone_number",
            phones,
            f"Observed {len(phones)} associated contact phone placeholder(s) across connected portals.",
        )

    ips = by_cat.get(IndicatorCategory.IP_ADDRESS, [])
    if ips:
        _add_action(
            "ip_address",
            ips,
            f"Recorded {len(ips)} contextual hosting IP address(es) supporting connected domain(s).",
        )

    return actions


def build_limitations_and_confidence(
    bundle: NormalizedInvestigationBundle,
    timeline: Iterable[TimelineEvent],
) -> LimitationsAndConfidenceSection:
    """Section H: Explicit confidence breakdown, unverified gaps, and non-attribution bounds."""
    strong_rels = [r for r in bundle.relationships if not r.is_weak_context]
    weak_rels = [r for r in bundle.relationships if r.is_weak_context]
    missing_date_events = [e for e in timeline if e.date_status == MISSING_DATE_LABEL]

    strong_summary = (
        f"{len(strong_rels)} relationship(s) carry High or Medium confidence based on exact technical "
        "matches (SSL/TLS certificates, phishing kits, tracking IDs, UPI IDs, or contact details)."
        if strong_rels
        else "No high- or medium-confidence technical relationships were discovered."
    )
    weak_summary = (
        f"{len(weak_rels)} relationship(s) are Low or Very Low confidence (shared IP address or hosting provider) "
        "and are presented strictly as contextual evidence."
        if weak_rels
        else "No weak hosting IP or provider relationships were observed."
    )

    unverified: List[str] = [
        "Actual domain registrant or payment account ownership cannot be verified inside the synthetic dataset.",
        "Live website content, active takedown status, and financial transaction logs are outside dataset scope.",
    ]
    if missing_date_events:
        unverified.append(
            f"{len(missing_date_events)} timeline record(s) have no timestamp in the dataset and are marked '{MISSING_DATE_LABEL}'."
        )

    non_attributable: List[str] = [
        "This report maps technical infrastructure only and never identifies, locates, or profiles individuals.",
        "Shared hosting IP addresses or commercial hosting providers do not establish that co-hosted websites belong to the same scam operation.",
        "Reusing an off-the-shelf phishing kit or common tracking tag indicates technical similarity and does not by itself prove single-operator control.",
    ]

    return LimitationsAndConfidenceSection(
        indicators_discovered_summary=(
            f"Discovered {len(bundle.indicators)} indicator(s) and {len(bundle.relationships)} relationship(s) "
            f"starting from {bundle.seed_indicator.value}."
        ),
        strong_evidence_summary=strong_summary,
        weak_evidence_summary=weak_summary,
        unverified_information=unverified,
        non_attributable_conclusions=non_attributable,
    )
