"""Deterministic generator for the three planted scam campaigns (A, B, C)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import random
from typing import Any, Callable

from backend.engine.policy import STRONG_RELATIONSHIP_TYPES

AddIndicatorFn = Callable[[str, str, dict[str, Any] | None], dict[str, Any]]
AddRelationshipFn = Callable[[str, str, str], dict[str, Any]]


@dataclass(frozen=True)
class CampaignBlueprint:
    """Static synthetic blueprint for a single scam campaign."""

    key: str
    domain_prefixes: tuple[str, ...]
    brand_names: tuple[str, ...]
    registrars: tuple[str, ...]
    cert_numbers: tuple[int, ...]
    kit_value: str
    tracking_numbers: tuple[int, ...]
    upi_names: tuple[str, ...]
    phone_numbers: tuple[str, ...]
    emails: tuple[str, ...]
    ips: tuple[str, ...]


CAMPAIGN_BLUEPRINTS: tuple[CampaignBlueprint, ...] = (
    CampaignBlueprint(
        key="A",
        domain_prefixes=(
            "echallan-pay",
            "parivahan-fine",
            "traffic-notice",
            "challan-settle",
            "motor-fine-desk",
        ),
        brand_names=(
            "State Traffic Challan Portal",
            "Parivahan Fine Settlement",
            "City E-Challan Desk",
        ),
        registrars=("ExampleReg-IN", "BharatNames-Example"),
        cert_numbers=(101, 102, 103),
        kit_value="KIT-ECHALLAN",
        tracking_numbers=(101, 102, 103),
        upi_names=("trafficfine01", "echallandesk02", "parivahanpay03", "roadfine04"),
        phone_numbers=("+91-0000000101", "+91-0000000102", "+91-0000000103", "+91-0000000104"),
        emails=("help@challan-support.example", "notice@traffic-desk.example"),
        ips=("192.0.2.11", "192.0.2.12", "192.0.2.13"),
    ),
    CampaignBlueprint(
        key="B",
        domain_prefixes=(
            "fast-kyc",
            "bank-kyc-update",
            "account-reverify",
            "netbank-kyc",
            "kyc-alert-desk",
        ),
        brand_names=(
            "Customer KYC Verification Desk",
            "Digital Banking Re-KYC",
            "Account Compliance Portal",
        ),
        registrars=("ExampleCloudReg", "BharatNames-Example"),
        cert_numbers=(201, 202, 203),
        kit_value="KIT-BANKKYC",
        tracking_numbers=(201, 202, 203),
        upi_names=("kycverify01", "rekycportal02", "bankkyc03", "verifyfee04"),
        phone_numbers=("+91-0000000201", "+91-0000000202", "+91-0000000203", "+91-0000000204"),
        emails=("support@kyc-portal.example", "alerts@bank-verify.example"),
        ips=("198.51.100.21", "198.51.100.22", "198.51.100.23"),
    ),
    CampaignBlueprint(
        key="C",
        domain_prefixes=(
            "parcel-track",
            "courier-reschedule",
            "delivery-fee",
            "express-dispatch",
            "speedpost-confirm",
        ),
        brand_names=(
            "Express Parcel Redelivery",
            "National Courier Dispatch",
            "Speed Parcel Address Desk",
        ),
        registrars=("ExampleGlobalDNS", "ExampleReg-IN"),
        cert_numbers=(301, 302, 303),
        kit_value="KIT-COURIER",
        tracking_numbers=(301, 302, 303),
        upi_names=("parcelpay01", "redelivery02", "courierfee03", "dispatchdesk04"),
        phone_numbers=("+91-0000000301", "+91-0000000302", "+91-0000000303", "+91-0000000304"),
        emails=("dispatch@parcel-desk.example", "alerts@courier-help.example"),
        ips=("203.0.113.31", "203.0.113.32", "203.0.113.33"),
    ),
)

COMPONENT_REL_MAP: dict[str, str] = {
    "certificate": "uses_certificate",
    "phishing_kit": "uses_phishing_kit",
    "tracking_id": "contains_tracking_id",
    "upi": "references_upi",
    "phone": "references_phone",
    "email": "references_email",
}


def _verify_strong_connectivity(
    domain_ids: list[str],
    edges: list[tuple[str, str, str]],
) -> tuple[bool, list[set[str]]]:
    """Check whether all domain_ids form a single connected component over strong edges."""
    adj: dict[str, set[str]] = {did: set() for did in domain_ids}
    for src, tgt, rel_type in edges:
        if rel_type in STRONG_RELATIONSHIP_TYPES:
            adj.setdefault(src, set()).add(tgt)
            adj.setdefault(tgt, set()).add(src)

    visited: set[str] = set()
    components: list[set[str]] = []
    domain_set = set(domain_ids)

    for start in domain_ids:
        if start in visited:
            continue
        comp_domains: set[str] = set()
        queue: deque[str] = deque([start])
        visited.add(start)
        while queue:
            curr = queue.popleft()
            if curr in domain_set:
                comp_domains.add(curr)
            for nxt in adj.get(curr, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        if comp_domains:
            components.append(comp_domains)

    return len(components) == 1, components


def _wire_campaign_mesh(
    domains: list[dict[str, Any]],
    components_by_type: dict[str, list[dict[str, Any]]],
    ips: list[dict[str, Any]],
    rng: random.Random,
    add_relationship: AddRelationshipFn,
) -> None:
    """Wire a campaign's domains and components as a connected, non-clique mesh."""
    # Partition 20 domains: 16 backbone mesh domains + 4 single-shared-link leaf domains.
    backbone = domains[:16]
    leaves = domains[16:]

    # Pool of shared components used to form a sparse connected mesh across backbone domains.
    shared_pool: list[dict[str, Any]] = (
        components_by_type["certificate"]
        + components_by_type["tracking_id"]
        + components_by_type["upi"][:3]
        + components_by_type["phone"][:3]
        + components_by_type["email"][:1]
        + components_by_type["phishing_kit"]
    )

    # Reserve 2 low-sharing components for leaf domains' second strong link so leaves share
    # only one component with the rest of the campaign while keeping 2 strong links each.
    leaf_private_components = [
        components_by_type["upi"][3],
        components_by_type["phone"][3],
    ]

    domain_links: dict[str, set[str]] = {d["id"]: set() for d in domains}
    recorded_edges: list[tuple[str, str, str]] = []

    def link(dom: dict[str, Any], comp: dict[str, Any]) -> None:
        if comp["id"] in domain_links[dom["id"]]:
            return
        rel_type = COMPONENT_REL_MAP[comp["type"]]
        add_relationship(dom["id"], comp["id"], rel_type)
        domain_links[dom["id"]].add(comp["id"])
        recorded_edges.append((dom["id"], comp["id"], rel_type))

    # 1. Build a sparse chain through backbone domains via shared components (guarantees connectivity).
    for idx, dom in enumerate(backbone):
        comp_a = shared_pool[idx % len(shared_pool)]
        comp_b = shared_pool[(idx + 1) % len(shared_pool)]
        link(dom, comp_a)
        link(dom, comp_b)

    # 2. Add 0-1 extra random strong links per backbone domain (2-3 strong links total).
    for dom in backbone:
        target_deg = rng.choice([2, 3])
        attempts = 0
        while len(domain_links[dom["id"]]) < target_deg and attempts < 20:
            attempts += 1
            candidate = rng.choice(shared_pool)
            link(dom, candidate)

    # Ensure the unused secondary email is also referenced by 2 backbone domains.
    secondary_email = components_by_type["email"][1]
    for dom in rng.sample(backbone, 2):
        if len(domain_links[dom["id"]]) < 3:
            link(dom, secondary_email)

    # 3. Wire the 4 leaf domains: each gets 1 shared bridge component + 1 low-degree component.
    bridge_candidates = components_by_type["certificate"] + components_by_type["tracking_id"]
    for idx, dom in enumerate(leaves):
        bridge_comp = bridge_candidates[idx % len(bridge_candidates)]
        link(dom, bridge_comp)
        if idx < len(leaf_private_components):
            link(dom, leaf_private_components[idx])
        else:
            extra_comp = shared_pool[(idx * 3 + 2) % len(shared_pool)]
            link(dom, extra_comp)

    # 4. Verify strong-edge connectivity across all 20 domains; bridge if disconnected.
    domain_ids = [d["id"] for d in domains]
    is_connected, groups = _verify_strong_connectivity(domain_ids, recorded_edges)
    while not is_connected:
        main_group = max(groups, key=len)
        other_group = next(g for g in groups if g is not main_group)
        dom_a = next(d for d in domains if d["id"] in main_group)
        dom_b = next(d for d in domains if d["id"] in other_group)
        bridge = rng.choice(components_by_type["certificate"])
        link(dom_a, bridge)
        link(dom_b, bridge)
        is_connected, groups = _verify_strong_connectivity(domain_ids, recorded_edges)

    # 5. Wire every domain to one of the campaign's 3 IPs (low-confidence hosting context).
    for idx, dom in enumerate(domains):
        ip_rec = ips[idx % len(ips)] if idx < len(ips) else rng.choice(ips)
        add_relationship(dom["id"], ip_rec["id"], "hosted_on_ip")


def generate_campaigns(
    rng: random.Random,
    add_indicator: AddIndicatorFn,
    add_relationship: AddRelationshipFn,
) -> dict[str, dict[str, Any]]:
    """Generate Campaigns A, B, and C with connected strong-edge meshes.

    Returns a dictionary keyed by campaign key ("A", "B", "C") containing the
    generated indicator records for downstream decoy wiring and answer-key export.
    """
    campaigns_data: dict[str, dict[str, Any]] = {}

    for bp in CAMPAIGN_BLUEPRINTS:
        domains: list[dict[str, Any]] = []
        for idx in range(1, 21):
            prefix = bp.domain_prefixes[(idx - 1) // 4]
            domain_val = f"{prefix}-{idx:02d}.example"
            meta = {
                "brand": bp.brand_names[(idx - 1) % len(bp.brand_names)],
                "registrar": bp.registrars[(idx - 1) % len(bp.registrars)],
            }
            domains.append(add_indicator("domain", domain_val, meta))

        certs = [
            add_indicator("certificate", f"CERT-{num}", {"issuer": "ExampleTLS-CA"})
            for num in bp.cert_numbers
        ]
        kits = [
            add_indicator("phishing_kit", bp.kit_value, {"template_family": bp.kit_value})
        ]
        trackings = [
            add_indicator("tracking_id", f"TRACK-{num}", {"vendor": "ExampleMetrics"})
            for num in bp.tracking_numbers
        ]
        upis = [
            add_indicator("upi", f"{name}@upi.example", {"psp": "upi.example"})
            for name in bp.upi_names
        ]
        phones = [
            add_indicator("phone", num, {"contact_type": "helpline"})
            for num in bp.phone_numbers
        ]
        emails = [
            add_indicator("email", eml, {"contact_type": "support"})
            for eml in bp.emails
        ]
        ips = [
            add_indicator("ip", ip_val, {"subnet": ".".join(ip_val.split(".")[:3]) + ".0/24"})
            for ip_val in bp.ips
        ]

        components_by_type = {
            "certificate": certs,
            "phishing_kit": kits,
            "tracking_id": trackings,
            "upi": upis,
            "phone": phones,
            "email": emails,
        }

        _wire_campaign_mesh(domains, components_by_type, ips, rng, add_relationship)

        all_records = domains + certs + kits + trackings + upis + phones + emails + ips
        campaigns_data[bp.key] = {
            "domains": domains,
            "certificates": certs,
            "phishing_kit": kits[0],
            "tracking_ids": trackings,
            "upis": upis,
            "phones": phones,
            "emails": emails,
            "ips": ips,
            "all_values": [rec["value"] for rec in all_records],
        }

    return campaigns_data
