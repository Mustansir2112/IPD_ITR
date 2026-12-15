"""Reviewed statutory notes. Build small sparse vectors per request, with no cross-year cache."""
from collections import Counter
from hashlib import sha256
from math import hypot
import re

from tax.policies import Policy, SOURCES, FY24, FY25

CIRCULARS = {
    FY24: ("CBDT 3/2025", "https://incometaxindia.gov.in/news/circular-no-03-2025.pdf",
           "Salary withholding guidance for the 2024-25 financial year."),
    FY25: ("CBDT 2/2026", "https://wmstatic-prd.incometaxindia.gov.in/documents/81799/15520974/Circular-2-2026.pdf/b6319b70-ef3c-0496-867e-a50ca390b724?t=1774515911888",
           "Extension for issuing TDS certificates for the quarter ended December 2025. No slab change."),
}


def chunks(policy: Policy) -> list[dict]:
    primary = SOURCES[policy.sources[0]]
    sections, caps = policy.sections, policy.limits
    rows = [
        ("new_regime", "Individual default regime. Keep special-rate gains separate from ordinary slab income.", primary),
        ("standard_deduction", f"Salary deduction limited to salary and {caps.standard_new} new or {caps.standard_old} old.", primary),
        ("rebate", f"Resident individual rebate. New regime threshold {policy.rebate[0]}, cap {policy.rebate[1]}. "
         "Use total income and check special-rate exclusions and marginal relief.", primary),
        ("investments", f"Old regime aggregate {caps.investments} including eligible annuity and employee pension contributions.", primary),
        ("additional_nps", f"Additional individual NPS up to {caps.additional_nps} under old regime only. No duplicate claim.", primary),
        ("employer_nps", "Employer NPS uses qualifying salary and employer category. Separate from employee payments.", primary),
        ("health_insurance", f"Old regime health insurance limits of {caps.health} or {caps.senior_health} for eligible senior coverage.", primary),
        ("housing", "Check self-occupied housing loan interest conditions and acquisition dates before claiming.", primary),
        ("donations", "Check recipient, category, payment mode and qualifying ceiling. Never infer a claim.", primary),
        ("equity_ltcg", "Verify STT and holding period. Annual equity exemption is shared across all eligible disposals.", primary),
    ]
    if policy.key in CIRCULARS:
        title, url, note = CIRCULARS[policy.key]
        rows.append((title, note, url))
    if not policy.assessment:
        rows.extend([
            ("Finance Act 2026 s.3 and First Schedule I-B", "Surcharge has separate marginal relief and special income caps. Apply 4% cess last.", SOURCES["finance"]),
            ("Notification 22/2026 Rule 279", "HRA higher percentage cities include " + ", ".join(policy.cities), SOURCES["rules"]),
            ("Rule 215", "Salary TDS certificate Form 130. Other withholding uses Form 131.", SOURCES["rules"]),
            ("Rule 245 / s.510", "Form 168 annual information statement includes TDS, TCS, tax payments and transactions.", SOURCES["annual"]),
            ("Form 168 guidance", "Use Form 168 from TY 2026-27 for annual tax information.", SOURCES["transition"]),
        ])
    return [dict(tax_period=policy.key, legislation=policy.law, policy_id=policy.metadata()["policy_id"],
                 section=sections.get(key, key), topic=key, effective_date=f"{policy.start}-04-01",
                 version=sha256((text + url + policy.key).encode()).hexdigest()[:16],
                 source_url=url, superseded=False, text=text) for key, text, url in rows]


def _vector(text: str) -> dict[str, float]:
    counts = Counter(re.findall(r"[a-z0-9]+", text.lower().replace("_", " ")))
    length = hypot(*counts.values()) or 1.
    return {word: count / length for word, count in counts.items()}


def retrieve(policy: Policy, query: str) -> list[dict]:
    vector = _vector(query)
    ranked = []
    for row in chunks(policy):
        if row["tax_period"] != policy.key or row["legislation"] != policy.law or row["superseded"]:
            continue
        terms = _vector(" ".join((row["topic"], row["section"], row["text"])))
        score = sum(weight * terms.get(word, 0.) for word, weight in vector.items())
        if score > 0:
            ranked.append((score, row))
    return [row for _, row in sorted(ranked, key=lambda pair: -pair[0])]
