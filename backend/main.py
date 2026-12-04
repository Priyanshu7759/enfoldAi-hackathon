"""FastAPI application entry point serving indexed indicator lookup, Pivot Engine API, and Case File generation."""

import json
import re
import textwrap
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from backend.models.schemas import (
    CaseFileLimitations,
    CaseFileOverview,
    CaseFileRequest,
    CaseFileResponse,
    ConfidenceLevel,
    ConnectionChain,
    DiscoveredIndicator,
    EvidenceTableRow,
    GraphEdge,
    GraphNode,
    HealthResponse,
    IndicatorRecord,
    IndicatorSuggestion,
    IndicatorType,
    InvestigateRequest,
    InvestigateResponse,
    InvestigationGraph,
    InvestigationStats,
    RecommendedAction,
    RelationshipRecord,
    SeedIndicatorType,
    TimelineEvent,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
WORLD_PATH = DATA_DIR / "world.json"
RELATIONSHIPS_PATH = DATA_DIR / "relationships.json"

CONFIDENCE_RANK: Dict[ConfidenceLevel, int] = {
    ConfidenceLevel.HIGH: 4,
    ConfidenceLevel.MEDIUM: 3,
    ConfidenceLevel.LOW: 2,
    ConfidenceLevel.VERY_LOW: 1,
}

app = FastAPI(
    title="Scam Intelligence & Investigation Platform API",
    version="0.2.0",
    description="REST API for Pivot Engine (Part A) and Automated Case File Generation (Part C).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _load_indexed_dataset() -> Tuple[Dict[str, dict], Dict[str, dict], List[dict], Dict[str, List[Tuple[dict, str]]]]:
    """Load world.json and relationships.json into indexed lookup tables (never touches evaluation/answer_key.json)."""
    world = _load_json(WORLD_PATH)
    rel_data = _load_json(RELATIONSHIPS_PATH)

    raw_indicators = world.get("indicators", [])
    raw_relationships = rel_data.get("relationships", [])

    by_id: Dict[str, dict] = {item["id"]: item for item in raw_indicators}
    by_value: Dict[str, dict] = {item["value"].lower(): item for item in raw_indicators}
    adjacency: Dict[str, List[Tuple[dict, str]]] = {item["id"]: [] for item in raw_indicators}

    for rel in raw_relationships:
        src = rel.get("source_id") or rel.get("source")
        tgt = rel.get("target_id") or rel.get("target")
        if src in adjacency and tgt in by_id:
            adjacency[src].append((rel, tgt))
        if tgt in adjacency and src in by_id:
            adjacency[tgt].append((rel, src))

    return by_id, by_value, raw_relationships, adjacency


def _normalize_seed_input(raw_value: str) -> str:
    cleaned = raw_value.strip()
    cleaned = re.sub(r"^https?://", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split("/")[0].strip()


def _pick_higher_confidence(a: ConfidenceLevel, b: ConfidenceLevel) -> ConfidenceLevel:
    return a if CONFIDENCE_RANK.get(a, 0) >= CONFIDENCE_RANK.get(b, 0) else b


def _normalize_confidence_level(raw_level: str) -> ConfidenceLevel:
    key = str(raw_level or "Low").strip().lower().replace(" ", "_")
    mapping = {
        "high": ConfidenceLevel.HIGH,
        "medium": ConfidenceLevel.MEDIUM,
        "low": ConfidenceLevel.LOW,
        "very_low": ConfidenceLevel.VERY_LOW,
    }
    return mapping.get(key, ConfidenceLevel.LOW)


def _run_pivot_investigation(payload: InvestigateRequest) -> InvestigateResponse:
    started = time.perf_counter()
    by_id, by_value, raw_relationships, adjacency = _load_indexed_dataset()
    if not by_id:
        raise HTTPException(status_code=503, detail="Synthetic dataset is not loaded.")

    cleaned_seed = _normalize_seed_input(payload.indicator)
    seed_raw = by_value.get(cleaned_seed.lower())
    if not seed_raw:
        raise HTTPException(
            status_code=404,
            detail=f"Indicator '{cleaned_seed}' was not found in the synthetic dataset.",
        )

    seed_type_val = seed_raw.get("type")
    supported_vals = {t.value for t in SeedIndicatorType}
    if seed_type_val not in supported_vals:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported seed indicator type '{seed_type_val}'. Supported types: domain, upi_id, phone.",
        )

    if payload.indicator_type and seed_type_val != payload.indicator_type.value:
        raise HTTPException(
            status_code=400,
            detail=f"Indicator '{seed_raw['value']}' is of type '{seed_type_val}', not '{payload.indicator_type.value}'.",
        )

    discovered_meta: Dict[str, dict] = {
        seed_raw["id"]: {
            "raw": seed_raw,
            "hop_distance": 0,
            "attribution_strength": ConfidenceLevel.HIGH,
            "is_contextual_only": False,
        }
    }
    included_rel_ids: Set[str] = set()
    queue: deque[Tuple[str, int]] = deque([(seed_raw["id"], 0)])

    while queue:
        node_id, depth = queue.popleft()
        if depth >= payload.max_depth:
            continue

        for rel, neighbor_id in adjacency.get(node_id, []):
            neighbor = by_id.get(neighbor_id)
            if not neighbor:
                continue

            conf_level = _normalize_confidence_level(
                rel.get("confidence_level") or rel.get("confidence") or "Low"
            )
            is_weak = bool(rel.get("is_weak_context", conf_level in {ConfidenceLevel.LOW, ConfidenceLevel.VERY_LOW}))

            if is_weak:
                if payload.include_weak_context:
                    included_rel_ids.add(rel["id"])
                    if neighbor_id not in discovered_meta:
                        discovered_meta[neighbor_id] = {
                            "raw": neighbor,
                            "hop_distance": depth + 1,
                            "attribution_strength": conf_level,
                            "is_contextual_only": True,
                        }
                continue

            included_rel_ids.add(rel["id"])
            existing = discovered_meta.get(neighbor_id)
            if not existing:
                discovered_meta[neighbor_id] = {
                    "raw": neighbor,
                    "hop_distance": depth + 1,
                    "attribution_strength": conf_level,
                    "is_contextual_only": False,
                }
                queue.append((neighbor_id, depth + 1))
            else:
                existing["attribution_strength"] = _pick_higher_confidence(
                    existing["attribution_strength"], conf_level
                )
                if existing["is_contextual_only"]:
                    existing["is_contextual_only"] = False
                    queue.append((neighbor_id, depth + 1))

    # Attach 1-hop weak decoys connected to contextual nodes without expanding further
    if payload.include_weak_context:
        contextual_ids = [nid for nid, info in discovered_meta.items() if info["is_contextual_only"]]
        for node_id in contextual_ids:
            node_hop = discovered_meta[node_id]["hop_distance"]
            for rel, neighbor_id in adjacency.get(node_id, []):
                conf_level = _normalize_confidence_level(
                    rel.get("confidence_level") or rel.get("confidence") or "Low"
                )
                is_weak = bool(rel.get("is_weak_context", conf_level in {ConfidenceLevel.LOW, ConfidenceLevel.VERY_LOW}))
                if is_weak and neighbor_id not in discovered_meta and neighbor_id in by_id:
                    included_rel_ids.add(rel["id"])
                    discovered_meta[neighbor_id] = {
                        "raw": by_id[neighbor_id],
                        "hop_distance": node_hop + 1,
                        "attribution_strength": conf_level,
                        "is_contextual_only": True,
                    }

    discovered_indicators: List[DiscoveredIndicator] = []
    for ind_id, info in sorted(
        discovered_meta.items(), key=lambda kv: (kv[1]["hop_distance"], kv[0])
    ):
        raw = info["raw"]
        discovered_indicators.append(
            DiscoveredIndicator(
                id=raw["id"],
                type=IndicatorType(raw["type"]),
                value=raw["value"],
                label=raw.get("label", raw["value"]),
                first_seen=raw.get("first_seen"),
                metadata=raw.get("metadata", {}),
                hop_distance=info["hop_distance"],
                attribution_strength=info["attribution_strength"],
                is_contextual_only=info["is_contextual_only"],
            )
        )

    relationships: List[RelationshipRecord] = []
    for rel in raw_relationships:
        if rel["id"] not in included_rel_ids:
            continue
        src_id = rel.get("source_id") or rel.get("source")
        tgt_id = rel.get("target_id") or rel.get("target")
        conf_level = _normalize_confidence_level(
            rel.get("confidence_level") or rel.get("confidence") or "Low"
        )
        is_weak = bool(rel.get("is_weak_context", conf_level in {ConfidenceLevel.LOW, ConfidenceLevel.VERY_LOW}))
        relationships.append(
            RelationshipRecord(
                id=rel["id"],
                source_id=src_id,
                target_id=tgt_id,
                source_value=by_id[src_id]["value"],
                target_value=by_id[tgt_id]["value"],
                relationship_type=rel.get("relationship_type") or rel.get("type") or "related_to",
                confidence_score=float(rel.get("confidence_score", 0.9 if not is_weak else 0.3)),
                confidence_level=conf_level,
                is_weak_context=is_weak,
                evidence=rel.get("evidence", "Recorded in synthetic dataset."),
                observed_at=rel.get("observed_at"),
            )
        )

    category_counts: Dict[str, int] = {}
    for ind in discovered_indicators:
        category_counts[ind.type.value] = category_counts.get(ind.type.value, 0) + 1

    strong_count = sum(1 for r in relationships if not r.is_weak_context)
    weak_count = sum(1 for r in relationships if r.is_weak_context)

    graph = InvestigationGraph(
        nodes=[
            GraphNode(
                id=ind.id,
                type=ind.type,
                value=ind.value,
                label=ind.label,
                is_seed=(ind.id == seed_raw["id"]),
                hop_distance=ind.hop_distance,
                attribution_strength=ind.attribution_strength,
                is_contextual_only=ind.is_contextual_only,
                first_seen=ind.first_seen,
                metadata=ind.metadata,
            )
            for ind in discovered_indicators
        ],
        edges=[
            GraphEdge(
                id=rel.id,
                source=rel.source_id,
                target=rel.target_id,
                relationship_type=rel.relationship_type,
                confidence_score=rel.confidence_score,
                confidence_level=rel.confidence_level,
                is_weak_context=rel.is_weak_context,
                evidence=rel.evidence,
                observed_at=rel.observed_at,
            )
            for rel in relationships
        ],
    )

    chains = [
        ConnectionChain(
            chain_id=f"CHAIN-{idx + 1:02d}",
            summary=f"{rel.source_value} <-> {rel.target_value} ({rel.relationship_type.replace('_', ' ')})",
            confidence_level=rel.confidence_level,
            steps=[rel.evidence],
        )
        for idx, rel in enumerate([r for r in relationships if not r.is_weak_context][:8])
    ]

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return InvestigateResponse(
        investigation_id=f"INV-{seed_raw['id']}",
        investigated_at=datetime.now(timezone.utc).isoformat(),
        elapsed_ms=elapsed_ms,
        seed_indicator=IndicatorRecord(
            id=seed_raw["id"],
            type=IndicatorType(seed_raw["type"]),
            value=seed_raw["value"],
            label=seed_raw.get("label", seed_raw["value"]),
            first_seen=seed_raw.get("first_seen"),
            metadata=seed_raw.get("metadata", {}),
        ),
        summary_stats=InvestigationStats(
            total_indicators=len(discovered_indicators),
            total_relationships=len(relationships),
            strong_connections=strong_count,
            weak_connections=weak_count,
            category_counts=category_counts,
        ),
        discovered_indicators=discovered_indicators,
        relationships=relationships,
        graph=graph,
        connection_chains=chains,
    )


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    world = _load_json(WORLD_PATH)
    relationships = _load_json(RELATIONSHIPS_PATH)
    indicators = world.get("indicators", [])
    rels = relationships.get("relationships", [])
    return HealthResponse(
        status="ok",
        dataset_loaded=bool(indicators),
        total_indicators=len(indicators),
        total_relationships=len(rels),
        supported_seed_types=[
            SeedIndicatorType.DOMAIN,
            SeedIndicatorType.UPI_ID,
            SeedIndicatorType.PHONE,
        ],
    )


@app.get("/api/indicators/suggestions", response_model=List[IndicatorSuggestion])
def list_indicator_suggestions(
    q: str = Query(default="", description="Optional substring filter"),
    type: Optional[SeedIndicatorType] = Query(default=None),
) -> List[IndicatorSuggestion]:
    world = _load_json(WORLD_PATH)
    supported_types = {t.value for t in SeedIndicatorType}
    query_lower = q.strip().lower()

    results: List[IndicatorSuggestion] = []
    for item in world.get("indicators", []):
        if item.get("type") not in supported_types:
            continue
        if type and item.get("type") != type.value:
            continue
        if (
            query_lower
            and query_lower not in item.get("value", "").lower()
            and query_lower not in item.get("label", "").lower()
        ):
            continue
        results.append(
            IndicatorSuggestion(
                id=item["id"],
                type=item["type"],
                value=item["value"],
                label=item.get("label", item["value"]),
                first_seen=item.get("first_seen"),
            )
        )
    return results


@app.post("/api/investigate", response_model=InvestigateResponse)
def investigate_indicator(payload: InvestigateRequest) -> InvestigateResponse:
    return _run_pivot_investigation(payload)


_CASE_CACHE: Dict[str, CaseFileResponse] = {}


def _escape_pdf_text(text: str) -> str:
    ascii_safe = text.encode("latin-1", "replace").decode("latin-1")
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_minimal_pdf(lines: List[Tuple[str, bool]]) -> bytes:
    """Generate a valid multi-page PDF 1.4 document using standard Helvetica fonts."""
    lines_per_page = 46
    pages_lines = [
        lines[i : i + lines_per_page]
        for i in range(0, max(1, len(lines)), lines_per_page)
    ]

    # Object layout:
    # 1: Catalog
    # 2: Pages
    # 3: Font regular (/F1)
    # 4: Font bold (/F2)
    # For each page p (0..N-1): Page obj (5 + 2*p), Content obj (6 + 2*p)
    num_pages = len(pages_lines)
    page_ids = [5 + 2 * i for i in range(num_pages)]

    objects: List[bytes] = []
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n".encode("latin-1"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for idx, page_chunk in enumerate(pages_lines):
        page_obj_id = 5 + 2 * idx
        content_obj_id = 6 + 2 * idx
        stream_cmds = ["BT", "/F1 10 Tf"]
        y = 755
        for text_line, is_heading in page_chunk:
            font = "/F2 11 Tf" if is_heading else "/F1 9.5 Tf"
            stream_cmds.append(font)
            stream_cmds.append(f"1 0 0 1 46 {y} Tm ({_escape_pdf_text(text_line)}) Tj")
            y -= 15
        stream_cmds.append(f"/F1 8 Tf 1 0 0 1 46 28 Tm (Page {idx + 1} of {num_pages} | Synthetic World Evidence Only) Tj")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1")

        objects.append(
            f"{page_obj_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_obj_id} 0 R >>\nendobj\n".encode("latin-1")
        )
        objects.append(
            f"{content_obj_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )

    pdf_parts = [b"%PDF-1.4\n"]
    offsets = [0]
    current_offset = len(pdf_parts[0])
    for obj in objects:
        offsets.append(current_offset)
        pdf_parts.append(obj)
        current_offset += len(obj)

    xref_offset = current_offset
    xref_lines = [f"xref\n0 {len(offsets)}\n", "0000000000 65535 f \n"]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n")
    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    )
    pdf_parts.append("".join(xref_lines).encode("latin-1"))
    pdf_parts.append(trailer.encode("latin-1"))
    return b"".join(pdf_parts)


def _render_case_file_pdf_bytes(case_file: CaseFileResponse) -> bytes:
    lines: List[Tuple[str, bool]] = []

    def add_heading(title: str) -> None:
        lines.append(("", False))
        lines.append((title, True))

    def add_wrapped(text: str, prefix: str = "") -> None:
        for wrapped in textwrap.wrap(text, width=88) or [""]:
            lines.append((f"{prefix}{wrapped}", False))

    ov = case_file.overview
    lines.append((f"SCAM INTELLIGENCE CASE FILE: {ov.case_id}", True))
    add_wrapped("Synthetic Cybercrime Environment Report - Infrastructure Only (Never Individuals)")
    add_wrapped(f"Seed Indicator: {ov.seed_indicator} ({ov.seed_category.value})")
    add_wrapped(f"Generated: {ov.generated_at} | Investigation ID: {ov.investigation_id}")

    add_heading("A. EXECUTIVE SUMMARY")
    add_wrapped(case_file.executive_summary)

    add_heading("B. INVESTIGATION OVERVIEW")
    add_wrapped(f"Total Discovered Indicators: {ov.total_discovered_indicators}")
    add_wrapped(f"Total Discovered Relationships: {ov.total_discovered_relationships}")
    add_wrapped(f"Categories: {', '.join(ov.infrastructure_categories)}")

    add_heading("C. EVIDENCE AND INDICATOR TABLE")
    for row in case_file.evidence_table:
        tag = "WEAK CONTEXT" if row.is_weak_context else "STRONG"
        add_wrapped(f"[{row.confidence_level.value} | {tag}] {row.indicator_value} ({row.relationship_summary})")
        add_wrapped(f"  Evidence: {row.supporting_evidence}")

    add_heading("D. INFRASTRUCTURE RELATIONSHIP ANALYSIS")
    for item in case_file.relationship_analysis:
        add_wrapped(f"- {item}")

    add_heading("E. INVESTIGATION GRAPH SUMMARY")
    add_wrapped(
        f"Graph contains {len(case_file.graph_snapshot.nodes)} nodes and "
        f"{len(case_file.graph_snapshot.edges)} edges."
    )

    add_heading("F. CHRONOLOGICAL TIMELINE")
    if case_file.timeline:
        for evt in case_file.timeline:
            add_wrapped(f"{evt.date} [{evt.source_record_id}]: {evt.event_description}")
    else:
        add_wrapped("No dated events available in dataset.")

    add_heading("G. RECOMMENDED ACTIONS")
    for act in case_file.recommended_actions:
        add_wrapped(f"[{act.priority}] {act.title} -> {act.recipient}")
        add_wrapped(f"  Rationale: {act.rationale}")
        add_wrapped(f"  Indicators: {', '.join(act.supporting_indicators)}")

    add_heading("H. EVIDENCE LIMITATIONS AND CONFIDENCE")
    for item in case_file.limitations_and_confidence.weak_evidence_summary:
        add_wrapped(f"- Weak Context: {item}")
    for item in case_file.limitations_and_confidence.unverified_items:
        add_wrapped(f"- Unverified: {item}")
    for item in case_file.limitations_and_confidence.cannot_conclude:
        add_wrapped(f"- Boundary: {item}")

    return _build_minimal_pdf(lines)


@app.post("/api/case-file", response_model=CaseFileResponse)
def generate_case_file(payload: CaseFileRequest) -> CaseFileResponse:
    inv = payload.investigation_result
    if inv is None:
        if not payload.indicator:
            raise HTTPException(
                status_code=400,
                detail="Provide either investigation_result or indicator to generate a case file.",
            )
        inv = _run_pivot_investigation(InvestigateRequest(indicator=payload.indicator))

    seed = inv.seed_indicator
    ind_map = {ind.id: ind for ind in inv.discovered_indicators}
    non_seed_domains = [
        d for d in inv.discovered_indicators
        if d.type == IndicatorType.DOMAIN and d.id != seed.id and not d.is_contextual_only
    ]
    upis = [d for d in inv.discovered_indicators if d.type == IndicatorType.UPI_ID]
    phones = [d for d in inv.discovered_indicators if d.type == IndicatorType.PHONE]
    strong_artifacts = [
        d for d in inv.discovered_indicators
        if d.type in {IndicatorType.SSL_CERT, IndicatorType.PHISHING_KIT, IndicatorType.TRACKING_ID}
        and not d.is_contextual_only
    ]
    weak_rels = [r for r in inv.relationships if r.is_weak_context]

    summary_parts = [
        f"Investigation of suspicious {seed.type.value.replace('_', ' ')} '{seed.value}' "
        f"identified {inv.summary_stats.total_indicators} connected indicators across "
        f"{inv.summary_stats.total_relationships} documented relationships."
    ]
    if non_seed_domains:
        summary_parts.append(
            f"Strong technical fingerprints link it to {len(non_seed_domains)} additional "
            f"suspicious domain(s): {', '.join(d.value for d in non_seed_domains)}."
        )
    if weak_rels:
        summary_parts.append(
            f"{len(weak_rels)} weak hosting or provider overlap(s) are preserved strictly as "
            "contextual evidence and excluded from campaign attribution."
        )

    evidence_rows = [
        EvidenceTableRow(
            indicator_id=rel.target_id if rel.source_id == seed.id else rel.source_id,
            indicator_value=f"{rel.source_value} -> {rel.target_value}",
            indicator_type=ind_map.get(
                rel.target_id if rel.source_id == seed.id else rel.source_id, seed
            ).type,
            relationship_summary=rel.relationship_type.replace("_", " "),
            supporting_evidence=rel.evidence,
            confidence_level=rel.confidence_level,
            is_weak_context=rel.is_weak_context,
        )
        for rel in inv.relationships
    ]

    timeline_events = sorted(
        [
            TimelineEvent(
                date=ind.first_seen,
                indicator_id=ind.id,
                indicator_value=ind.value,
                event_description=f"{ind.type.value.replace('_', ' ').upper()} '{ind.value}' first recorded in synthetic dataset.",
                source_record_id=ind.id,
            )
            for ind in inv.discovered_indicators
            if ind.first_seen
        ],
        key=lambda e: e.date,
    )

    actions: List[RecommendedAction] = []
    if upis:
        actions.append(
            RecommendedAction(
                action_id="ACT-01",
                title="Refer synthetic UPI identifiers for payment review",
                recipient="Relevant Bank / Payment Investigation Desk",
                rationale=f"Identified {len(upis)} UPI identifier(s) referenced by connected pages.",
                supporting_indicators=[u.value for u in upis],
                priority="High",
            )
        )
    if non_seed_domains or seed.type == IndicatorType.DOMAIN:
        domain_vals = ([seed.value] if seed.type == IndicatorType.DOMAIN else []) + [
            d.value for d in non_seed_domains
        ]
        actions.append(
            RecommendedAction(
                action_id=f"ACT-{len(actions) + 1:02d}",
                title="Refer connected domains for takedown assessment",
                recipient="Cybercrime Takedown / Domain Abuse Authority",
                rationale="Connected domains share high-confidence technical fingerprints or payment handles.",
                supporting_indicators=domain_vals,
                priority="High",
            )
        )
    if strong_artifacts:
        actions.append(
            RecommendedAction(
                action_id=f"ACT-{len(actions) + 1:02d}",
                title="Preserve technical fingerprints for cross-case correlation",
                recipient="Digital Forensics / Threat Intelligence Unit",
                rationale="Shared certificates, phishing kits, and tracking IDs enable cross-campaign correlation.",
                supporting_indicators=[a.value for a in strong_artifacts],
                priority="Medium",
            )
        )
    if phones:
        actions.append(
            RecommendedAction(
                action_id=f"ACT-{len(actions) + 1:02d}",
                title="Include contact numbers as associated indicators",
                recipient="Telecom Fraud Verification Desk",
                rationale="Contact placeholders appear across related scam portals for verification.",
                supporting_indicators=[p.value for p in phones],
                priority="Medium",
            )
        )

    case_resp = CaseFileResponse(
        overview=CaseFileOverview(
            case_id=f"CASE-{inv.investigation_id.replace('INV-', '')}",
            investigation_id=inv.investigation_id,
            seed_indicator=seed.value,
            seed_category=seed.type,
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_discovered_indicators=inv.summary_stats.total_indicators,
            total_discovered_relationships=inv.summary_stats.total_relationships,
            infrastructure_categories=list(inv.summary_stats.category_counts.keys()),
        ),
        executive_summary=" ".join(summary_parts),
        evidence_table=evidence_rows,
        relationship_analysis=[
            f"[{r.confidence_level.value}] {r.evidence}" for r in inv.relationships
        ],
        graph_snapshot=inv.graph,
        timeline=timeline_events,
        recommended_actions=actions,
        limitations_and_confidence=CaseFileLimitations(
            strong_evidence_summary=[
                f"{r.source_value} <-> {r.target_value} ({r.confidence_level.value})"
                for r in inv.relationships
                if not r.is_weak_context
            ],
            weak_evidence_summary=[
                f"{r.source_value} <-> {r.target_value}: {r.evidence}"
                for r in weak_rels
            ],
            unverified_items=[
                "Operator identities cannot be verified from synthetic infrastructure records.",
                "Shared hosting IP or provider overlaps do not confirm common ownership.",
            ],
            cannot_conclude=[
                "The platform maps technical infrastructure only and never attributes activity to named individuals.",
            ],
        ),
    )
    _CASE_CACHE[case_resp.overview.case_id] = case_resp
    return case_resp


@app.post("/api/case-file/export/json")
def export_case_file_json(case_file: CaseFileResponse) -> Response:
    case_id = case_file.overview.case_id
    return Response(
        content=case_file.model_dump_json(indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.json"'},
    )


@app.post("/api/case-file/export/pdf")
def export_case_file_pdf(case_file: CaseFileResponse) -> Response:
    case_id = case_file.overview.case_id
    pdf_bytes = _render_case_file_pdf_bytes(case_file)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{case_id}.pdf"'},
    )


@app.get("/api/case-file/{case_id}/export/json")
def download_cached_case_json(case_id: str) -> Response:
    cached = _CASE_CACHE.get(case_id)
    if not cached:
        raise HTTPException(status_code=404, detail=f"Case file '{case_id}' not found.")
    return export_case_file_json(cached)


@app.get("/api/case-file/{case_id}/export/pdf")
def download_cached_case_pdf(case_id: str) -> Response:
    cached = _CASE_CACHE.get(case_id)
    if not cached:
        raise HTTPException(status_code=404, detail=f"Case file '{case_id}' not found.")
    return export_case_file_pdf(cached)
