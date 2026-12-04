# Synthetic Data Format, Indicator Types, Relationship Types & Campaign Structure

This specification defines the canonical data contracts for the **Scam Intelligence & Investigation Platform**, matching `backend/models/schemas.py`, `backend/engine/policy.py`, and `data/sample/*.sample.json`.

---

## 1. File Separation & Isolation

| File | Location | Access Rules | Purpose |
| :--- | :--- | :--- | :--- |
| **Indicators Dataset** | `data/world.json` (and `data/sample/world.sample.json`) | Read by Backend Engine | All synthetic indicators. **Must never contain campaign names or ground-truth hints.** |
| **Relationships Dataset** | `data/relationships.json` (and `data/sample/relationships.sample.json`) | Read by Backend Engine | Directed, typed relationships with `POLICY` confidence and sentence evidence. |
| **Ground-Truth Answer Key** | `evaluation/answer_key.json` | **Written only by generator; read only by validation/evaluation.** Never referenced in `backend/engine/`, `backend/reports/`, or `backend/main.py`. | Ground-truth campaign, legitimate, and decoy sets. |

---

## 2. Indicator Types (`world.json`)

| Enum Value | Description | Format / Safety Rule | Example Value |
| :--- | :--- | :--- | :--- |
| `domain` | Website address | Lowercase `*.example` | `echallan-pay-01.example` |
| `ip` | Hosting IPv4 address | RFC 5737 only (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`) | `192.0.2.10` |
| `upi` | Synthetic payment identifier | `<name>@upi.example` | `trafficfine01@upi.example` |
| `phone` | Fictional contact number | `+91-0000000NNN` | `+91-0000000101` |
| `certificate` | SSL/TLS certificate ID | `CERT-NNN` | `CERT-101` |
| `tracking_id` | Analytics / tracking tag ID | `TRACK-NNN` | `TRACK-501` |
| `phishing_kit` | Reusable phishing kit ID | `KIT-<NAME>` | `KIT-ECHALLAN` |
| `email` | Fictional contact email | `<name>@<something>.example` (domain must NOT contain `upi`) | `help@echallan-desk.example` |
| `provider` | Hosting provider node | Fictional provider identifier | `PROV-BHARATCLOUD` |

### Indicator Record Schema
```json
{
  "id": "IND-0001",
  "type": "domain",
  "value": "echallan-pay-01.example",
  "first_seen": "2026-11-18T09:15:00Z",
  "metadata": {
    "brand": "State Traffic Portal",
    "registrar": "ExampleReg-IN"
  }
}
```
- Sequential IDs: `IND-0001`, `IND-0002`, ...
- `first_seen`: ISO-8601 timestamp between `2026-11-15` and `2026-11-30`, or `null` (~10%).
- `metadata`: Neutral technical attributes (e.g., `brand`, `registrar`), **never** campaign labels or ground-truth hints.

---

## 3. Relationship Types & Policy (`backend/engine/policy.py`)

| `type` | `confidence` | `pivot` | `strong` | Evidence Format |
| :--- | :--- | :--- | :--- | :--- |
| `uses_certificate` | `high` | `true` | `true` | `"<domain> uses certificate <CERT-NNN>"` |
| `uses_phishing_kit` | `high` | `true` | `true` | `"<domain> uses phishing kit <KIT-NAME>"` |
| `contains_tracking_id` | `high` | `true` | `true` | `"<domain> contains tracking ID <TRACK-NNN>"` |
| `references_upi` | `high` | `true` | `true` | `"<domain> references UPI ID <upi>"` |
| `references_phone` | `high` | `true` | `true` | `"<domain> references phone number <phone>"` |
| `references_email` | `medium` | `true` | `true` | `"<domain> references contact email <email>"` |
| `hosted_on_ip` | `low` | `false` | `false` | `"<domain> is hosted on IP <ip>"` |
| `hosted_by_provider` | `very_low` | `false` | `false` | `"<domain> is hosted by provider <provider>"` |

### Relationship Record Schema
```json
{
  "id": "REL-0001",
  "source": "IND-0001",
  "target": "IND-0021",
  "type": "uses_certificate",
  "confidence": "high",
  "evidence": "echallan-pay-01.example uses certificate CERT-101",
  "observed_at": "2026-11-19T12:00:00Z"
}
```
- Sequential IDs: `REL-0001`, `REL-0002`, ...
- `observed_at`: Never earlier than its endpoints' non-null `first_seen`; ~10% `null`.

---

## 4. Campaigns & Decoys (`evaluation/answer_key.json`)

- **Campaign A:** Fake e-challan scam (~20 domains + 3 certs, 1 kit, 3 tracking IDs, 4 UPIs, 4 phones, 2 emails, 3 IPs), wired as a connected strong-edge mesh.
- **Campaign B:** Fake bank KYC scam (~20 domains + 3 certs, 1 kit, 3 tracking IDs, 4 UPIs, 4 phones, 2 emails, 3 IPs), wired as a connected strong-edge mesh.
- **Campaign C:** Fake courier scam (~20 domains + 3 certs, 1 kit, 3 tracking IDs, 4 UPIs, 4 phones, 2 emails, 3 IPs), wired as a connected strong-edge mesh.
- **4 Required Decoy Types:**
  1. `shared_hosting`: 3–4 legitimate domains `hosted_on_ip` the same IP as one scam domain.
  2. `shared_phishing_kit`: one Campaign B domain also uses Campaign A's phishing kit while retaining its own Campaign B strong links.
  3. `shared_provider`: one `provider` node with `hosted_by_provider` edges to 40+ mixed legitimate and scam domains.
  4. `generic_tracking_id`: one generic third-party `tracking_id` used by 30+ mostly legitimate domains plus 1–2 scam domains (degree > 25).

### `evaluation/answer_key.json` Format
```json
{
  "seed": 42,
  "campaigns": {
    "A": ["echallan-pay-01.example", "..."],
    "B": ["fast-kyc-01.example", "..."],
    "C": ["courier-track-01.example", "..."]
  },
  "legitimate": ["localbakery.example", "..."],
  "decoys": [
    {"type": "shared_hosting", "indicators": ["..."]},
    {"type": "shared_phishing_kit", "indicators": ["..."]},
    {"type": "shared_provider", "indicators": ["..."]},
    {"type": "generic_tracking_id", "indicators": ["..."]}
  ]
}
```
