"""Frozen individual tax policies. Return keys refer to the income period."""
from dataclasses import dataclass
from typing import Mapping

FY24 = "FY2024-25"
FY25 = "FY2025-26"
TY26 = "TY2026-27"
DEFAULT = TY26
SCHEMA = 2
SOURCES = {
    "act": "https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf",
    "finance": "https://www.incometaxindia.gov.in/documents/d/guest/finance-act-2026-pdf-1",
    "rules": "https://www.incometaxindia.gov.in/documents/81799/11848482/En-Notified-IT-Rules-2026-20-03-2026.pdf/a332bf2a-da14-8b94-dde2-5a2ea1428318?t=1773990110473",
    "annual": "https://www.incometaxindia.gov.in/documents/d/guest/fn-168",
    "fy24": "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-3",
    "fy25": "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1",
    "transition": "https://www.incometaxindia.gov.in/tax-services/process-annual-tax-statement-e-filing-form-26as-form-168"
}
Bands = tuple[tuple[float, float], ...]
INF = float("inf")
OLD = ((250000, 0.), (500000, .05), (1000000, .20), (INF, .30))
EARLY = ((300000, 0.), (700000, .05), (1000000, .10), (1200000, .15), (1500000, .20), (INF, .30))
CURRENT = ((400000, 0.), (800000, .05), (1200000, .10), (1600000, .15),
           (2000000, .20), (2400000, .25), (INF, .30))
CITIES = ("Mumbai", "Delhi", "Kolkata", "Chennai")
# Domain key, 1961 Act, 2025 Act. Omit provisions outside the simulator.
REFERENCES = (
    ("new_regime", "115BAC", "202"), ("rebate", "87A", "156"),
    ("standard_deduction", "16(ia)", "19(1) row 2"),
    ("professional_tax", "16(iii)", "19(1) row 1"),
    ("hra", "10(13A)", "11, Sch III row 11"), ("lta", "10(5)", "11, Sch III row 8"),
    ("investments", "80C", "123 + Sch XV"), ("annuity", "80CCC", "123 + Sch XV"),
    ("employee_nps", "80CCD(1)", "123 + Sch XV"), ("additional_nps", "80CCD(1B)", "124(3)"),
    ("employer_nps", "80CCD(2)", "124(1)-(2)"), ("health_insurance", "80D", "126"),
    ("education", "80E", "129"), ("donations", "80G", "133"),
    ("savings", "80TTA", "153(2)(a)"), ("deposits", "80TTB", "153(2)(b)"),
    ("housing", "24(b)", "22(1)(b)"), ("equity_stcg", "111A", "196"),
    ("property_ltcg", "112", "197"), ("equity_ltcg", "112A", "198"),
    ("business", "44AD", "58(2) row 1"), ("profession", "44ADA", "58(2) row 3"),
    ("rounding", "288A/B", "516"),
)


@dataclass(frozen=True)
class Limits:
    standard_old: int = 50000
    standard_new: int = 75000
    investments: int = 150000
    additional_nps: int = 50000
    employee: float = .10
    independent: float = .20
    employer: float = .10
    enhanced: float = .14
    health: int = 25000
    senior_health: int = 50000
    housing: int = 200000
    other_housing: int = 30000
    professional: int = 2500
    savings: int = 10000
    deposits: int = 50000
    donation_fraction: float = .10
    business: int = 20000000
    business_digital: int = 30000000
    profession: int = 5000000
    profession_digital: int = 7500000
    cash_limit: float = .05
    digital_rate: float = .06
    cash_rate: float = .08
    profession_rate: float = .50


@dataclass(frozen=True)
class Policy:
    key: str
    start: int
    assessment: str | None
    law: str
    new: Bands
    rebate: tuple[int, int]
    sources: tuple[str, ...]
    split_gains: bool = False
    enhanced_surcharge_excludes_gains: bool = True
    declared_profit_floor: bool = True
    qualifying_gains_months: tuple[int, int] = (12, 24)
    cities: tuple[str, ...] = CITIES
    forms: tuple[str, str, str] = ("16", "16A", "26AS")
    old: Bands = OLD
    senior: Bands = ((300000, 0.), *OLD[1:])
    super_senior: Bands = ((500000, 0.), *OLD[2:])
    old_rebate: tuple[int, int] = (500000, 12500)
    surcharge: Bands = ((50000000, .37), (20000000, .25), (10000000, .15), (5000000, .10))
    special_cap: float = .15
    cess: float = .04
    equity_exemption: int = 125000
    short_rate: float = .20
    long_rate: float = .125
    indexed_rate: float = .20
    limits: Limits = Limits()

    @property
    def year(self) -> str:
        return self.key[2:]

    @property
    def label(self) -> str:
        return f"FY {self.year} | AY {self.assessment}" if self.assessment else f"TY {self.year}"

    @property
    def sections(self) -> dict[str, str]:
        return {name: old if self.assessment else current for name, old, current in REFERENCES}

    def slabs(self, regime: str, age: str | None = None, resident: bool = True) -> Bands:
        if age not in (None, "below_60", "senior", "super_senior") or type(resident) is not bool:
            raise ValueError("Specify a valid age group and residence.")
        if regime == "new":
            return self.new
        if regime != "old":
            raise ValueError("Unknown regime")
        if resident and age == "super_senior":
            return self.super_senior
        return self.senior if resident and age == "senior" else self.old

    def document_label(self, text: str) -> str:
        if self.assessment:
            return text
        return (text.replace("Form 16 Part B", "Form 130 salary annexure")
                .replace("Form 16 Part A", "Form 130 TDS details")
                .replace("Form 16 ", "Form 130 ").replace("Form 26AS", "Form 168"))

    def metadata(self) -> dict:
        return dict(tax_period=self.key, policy_id=self.key + ".v1", legislation=self.law,
                    period_label=self.label, schema_version=SCHEMA, sections=self.sections,
                    financial_year=self.year, assessment_year=self.assessment,
                    effective_date=f"{self.start}-04-01", end_date=f"{self.start+1}-03-31",
                    sources=[SOURCES[k] for k in self.sources])


LEGACY = Policy(FY24, 2024, "2025-26", "Income-tax Act, 1961", EARLY, (700000, 25000),
                ("fy24",), split_gains=True, enhanced_surcharge_excludes_gains=False, declared_profit_floor=False)
INTERIM = Policy(FY25, 2025, "2026-27", "Income-tax Act, 1961", CURRENT, (1200000, 60000), ("fy25",))
LATEST = Policy(TY26, 2026, None, "Income-tax Act, 2025", CURRENT, (1200000, 60000),
                ("act", "finance", "rules", "annual", "transition"),
                cities=(*CITIES, "Hyderabad", "Pune", "Ahmedabad", "Bengaluru"),
                forms=("130", "131", "168"))
REGISTRY = {p.key: p for p in (LEGACY, INTERIM, LATEST)}


def get_policy(key: str) -> Policy:
    if not isinstance(key, str) or key not in REGISTRY:
        raise ValueError(f"Unsupported tax period: {key}")
    return REGISTRY[key]


def for_state(state: Mapping) -> Policy:
    """Read legacy records in place. Never write back inferred metadata."""
    if "tax_period" in state:
        p = get_policy(state["tax_period"])
    else:
        # Before schema 2 only FY 2024-25 existed. Unversioned low-level calls
        # retain that contract, and any supplied years must match it.
        p = LEGACY
    for key in ("financial_year", "assessment_year", "policy_id", "legislation", "schema_version"):
        if key in state and state[key] != p.metadata()[key]:
            raise ValueError(f"Conflicting or unsupported {key} for {p.key}")
    return p
