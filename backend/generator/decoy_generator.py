"""Deterministic generator for legitimate noise and all four required decoy types."""

from __future__ import annotations

import random
from typing import Any, Callable

AddIndicatorFn = Callable[[str, str, dict[str, Any] | None], dict[str, Any]]
AddRelationshipFn = Callable[[str, str, str], dict[str, Any]]

SHARED_HOSTING_LEGIT_DOMAINS: tuple[tuple[str, str], ...] = (
    ("localbakery.example", "Local Bakery & Cafe"),
    ("citybookshop.example", "City Bookshop"),
    ("greenvalleyclinic.example", "Green Valley Dental Clinic"),
    ("sunrisecafe.example", "Sunrise Coffee Roasters"),
)

LEGIT_BRAND_PREFIXES: tuple[str, ...] = (
    "kiranamart",
    "citydental",
    "oakwoodschool",
    "metrohardware",
    "sharmaelectronics",
    "freshfarmproduce",
    "lotuspharmacy",
    "heritagebooks",
)

LEGIT_REGISTRARS: tuple[str, ...] = (
    "ExampleLocalReg",
    "BharatNames-Example",
    "ExampleCivicDNS",
)

PROVIDER_NAMES: tuple[tuple[str, str], ...] = (
    ("PROV-BHARATCLOUD", "AS64512"),
    ("PROV-NETCORE", "AS64513"),
    ("PROV-INDIACLOUD", "AS64514"),
)


def _allocate_legit_ip(index: int) -> str:
    """Deterministically allocate unique RFC 5737 IPs outside campaign ranges (.11-.33)."""
    if index < 40:
        return f"192.0.2.{100 + index}"
    return f"198.51.100.{100 + (index - 40)}"


def generate_decoys_and_noise(
    rng: random.Random,
    campaigns_data: dict[str, dict[str, Any]],
    add_indicator: AddIndicatorFn,
    add_relationship: AddRelationshipFn,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Generate 80 legitimate noise domains, all 4 decoys, and return answer-key lists."""
    legitimate_values: list[str] = []
    legit_domains: list[dict[str, Any]] = []

    # Create 3 hosting providers; PROV-BHARATCLOUD will anchor Decoy 3 (40+ mixed domains).
    providers: list[dict[str, Any]] = []
    for prov_val, asn in PROVIDER_NAMES:
        prov_rec = add_indicator("provider", prov_val, {"asn": asn})
        providers.append(prov_rec)
        legitimate_values.append(prov_rec["value"])
    shared_provider = providers[0]

    # -----------------------------------------------------------------------
    # Legitimate Noise: 80 legit domains, each with its own IP, cert, and provider link
    # plus realistic contact emails/phones on a subset to target 400-500 total indicators.
    # -----------------------------------------------------------------------
    for idx in range(80):
        prefix = LEGIT_BRAND_PREFIXES[idx % len(LEGIT_BRAND_PREFIXES)]
        dom_val = f"{prefix}-{idx + 1:02d}.example"
        brand_label = f"{prefix.title()} Services {idx + 1}"
        registrar = LEGIT_REGISTRARS[idx % len(LEGIT_REGISTRARS)]

        dom_rec = add_indicator("domain", dom_val, {"brand": brand_label, "registrar": registrar})
        ip_rec = add_indicator("ip", _allocate_legit_ip(idx), {"subnet_type": "dedicated"})
        cert_rec = add_indicator("certificate", f"CERT-{501 + idx}", {"issuer": "ExampleTLS-CA"})

        add_relationship(dom_rec["id"], ip_rec["id"], "hosted_on_ip")
        add_relationship(dom_rec["id"], cert_rec["id"], "uses_certificate")

        # Assign first 30 legit domains to shared_provider; distribute remaining 50 across others.
        prov_rec = shared_provider if idx < 30 else providers[1 + (idx % 2)]
        add_relationship(dom_rec["id"], prov_rec["id"], "hosted_by_provider")

        legit_domains.append(dom_rec)
        legitimate_values.extend([dom_rec["value"], ip_rec["value"], cert_rec["value"]])

        # Add benign contact email on 35 legit domains and benign phone on 25 legit domains.
        if idx < 35:
            eml_val = f"contact@{dom_val}"
            eml_rec = add_indicator("email", eml_val, {"contact_type": "customer_service"})
            add_relationship(dom_rec["id"], eml_rec["id"], "references_email")
            legitimate_values.append(eml_rec["value"])

        if idx < 25:
            phn_val = f"+91-0000000{600 + idx:03d}"
            phn_rec = add_indicator("phone", phn_val, {"contact_type": "office_desk"})
            add_relationship(dom_rec["id"], phn_rec["id"], "references_phone")
            legitimate_values.append(phn_rec["value"])

    # -----------------------------------------------------------------------
    # Decoy 1: Shared hosting (4 legitimate domains hosted_on_ip same IP as a Campaign A domain)
    # -----------------------------------------------------------------------
    shared_ip_rec = campaigns_data["A"]["ips"][0]
    decoy1_indicators: list[str] = [shared_ip_rec["value"]]

    # Identify Campaign A domain(s) hosted on shared_ip_rec (first domain is deterministic).
    decoy1_scam_dom = campaigns_data["A"]["domains"][0]
    decoy1_indicators.append(decoy1_scam_dom["value"])

    for idx, (dom_val, brand) in enumerate(SHARED_HOSTING_LEGIT_DOMAINS):
        dom_rec = add_indicator(
            "domain",
            dom_val,
            {"brand": brand, "registrar": "ExampleLocalReg"},
        )
        cert_rec = add_indicator("certificate", f"CERT-{401 + idx}", {"issuer": "ExampleTLS-CA"})
        add_relationship(dom_rec["id"], shared_ip_rec["id"], "hosted_on_ip")
        add_relationship(dom_rec["id"], cert_rec["id"], "uses_certificate")
        add_relationship(dom_rec["id"], providers[1]["id"], "hosted_by_provider")

        legitimate_values.extend([dom_rec["value"], cert_rec["value"]])
        decoy1_indicators.append(dom_rec["value"])

    # -----------------------------------------------------------------------
    # Decoy 2: Shared phishing kit (1 Campaign B domain also uses Campaign A's kit)
    # -----------------------------------------------------------------------
    camp_a_kit = campaigns_data["A"]["phishing_kit"]
    camp_b_bridge_domain = rng.choice(campaigns_data["B"]["domains"][:8])
    add_relationship(camp_b_bridge_domain["id"], camp_a_kit["id"], "uses_phishing_kit")
    decoy2_indicators = [camp_b_bridge_domain["value"], camp_a_kit["value"]]

    # -----------------------------------------------------------------------
    # Decoy 3: Shared provider (one provider node with hosted_by_provider to 40+ mixed domains)
    # 30 legit domains already linked above + 15 scam domains (5 from A, B, C) = 45 total domains.
    # -----------------------------------------------------------------------
    decoy3_domains: list[str] = [d["value"] for d in legit_domains[:30]]
    for camp_key in ("A", "B", "C"):
        for scam_dom in campaigns_data[camp_key]["domains"][:5]:
            add_relationship(scam_dom["id"], shared_provider["id"], "hosted_by_provider")
            decoy3_domains.append(scam_dom["value"])

    decoy3_indicators = [shared_provider["value"]] + decoy3_domains

    # -----------------------------------------------------------------------
    # Decoy 4: Generic third-party analytics tracking ID (30+ legit + 1-2 scam, degree > 25)
    # -----------------------------------------------------------------------
    generic_track = add_indicator(
        "tracking_id",
        "TRACK-900",
        {"vendor": "PublicMetricsCDN", "scope": "multi_site_analytics"},
    )
    legitimate_values.append(generic_track["value"])

    decoy4_domains: list[str] = []
    for dom_rec in legit_domains[30:62]:  # 32 legitimate domains
        add_relationship(dom_rec["id"], generic_track["id"], "contains_tracking_id")
        decoy4_domains.append(dom_rec["value"])

    scam_track_dom_a = campaigns_data["A"]["domains"][10]
    scam_track_dom_c = campaigns_data["C"]["domains"][10]
    for scam_dom in (scam_track_dom_a, scam_track_dom_c):
        add_relationship(scam_dom["id"], generic_track["id"], "contains_tracking_id")
        decoy4_domains.append(scam_dom["value"])

    decoy4_indicators = [generic_track["value"]] + decoy4_domains

    decoys = [
        {"type": "shared_hosting", "indicators": decoy1_indicators},
        {"type": "shared_phishing_kit", "indicators": decoy2_indicators},
        {"type": "shared_provider", "indicators": decoy3_indicators},
        {"type": "generic_tracking_id", "indicators": decoy4_indicators},
    ]

    return legitimate_values, decoys
