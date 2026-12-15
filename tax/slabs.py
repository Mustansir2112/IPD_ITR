"""Compatibility helpers use the original period. New returns pass their own policy."""
from collections.abc import Sequence
from tax.money import percent_of
from tax.policies import LEGACY, Policy

OLD_SLABS = list(LEGACY.old)
OLD_SLABS_SENIOR = list(LEGACY.senior)
OLD_SLABS_SUPER_SENIOR = list(LEGACY.super_senior)
NEW_SLABS = list(LEGACY.new)
CESS_RATE = LEGACY.cess

AGE_BRACKETS = ("below_60", "senior", "super_senior")


def old_slabs_for_age(age_bracket: str | None) -> list:
    if age_bracket == "super_senior":
        return OLD_SLABS_SUPER_SENIOR
    if age_bracket == "senior":
        return OLD_SLABS_SENIOR
    return OLD_SLABS


def slab_breakdown(income: float, slabs: Sequence[tuple[float, float]]) -> list[dict[str, float]]:
    """Keep the occupied portion of each band, including the nil-rate band."""
    rows = []
    lower = 0.0
    for upper, rate in slabs:
        if income <= lower:
            break
        amount = min(income, upper) - lower
        rows.append({"amount": amount, "rate": rate, "tax": percent_of(amount, rate)})
        lower = upper
    return rows


def _apply_slabs(income: float, slabs: Sequence[tuple[float, float]]) -> float:
    return sum((row["tax"] for row in slab_breakdown(income, slabs)), 0.0)


def calculate_old_regime_tax(income: float, age_bracket: str | None = None, *,
                           policy: Policy = LEGACY, resident: bool = True) -> float:
    return _apply_slabs(income, policy.slabs("old", age_bracket, resident))


def calculate_new_regime_tax(income: float, policy: Policy = LEGACY) -> float:
    return _apply_slabs(income, policy.new)


def rebate_parts(policy: Policy, regime: str, resident: bool, total: float, slab_tax: float,
                 special: float = 0, protected: float = 0) -> tuple[float, float]:
    """Regular rebate and rebate marginal relief. Listed LTCG tax is protected."""
    if regime not in ("old", "new"):
        raise ValueError(f"Unknown regime: {regime}")
    if not resident:
        return 0., 0.
    limit, maximum = policy.rebate if regime == "new" else policy.old_rebate
    eligible = slab_tax + max(0., special - protected)
    cap = eligible if regime == "old" else slab_tax
    if total <= limit:
        return min(maximum, cap), 0.
    if regime == "old":
        return 0., 0.
    return 0., min(cap, max(0., eligible - (total - limit)))


def apply_rebate_87a(tax: float, income: float, regime: str, total_income: float | None = None,
                     *, policy: Policy = LEGACY, resident: bool = True) -> float:
    total = income if total_income is None else total_income
    return tax - sum(rebate_parts(policy, regime, resident, total, tax))


def apply_cess(tax: float) -> float:
    return tax * (1 + CESS_RATE)


def get_marginal_rate_old(income: float, age_bracket: str | None = None) -> float:
    for upper, rate in old_slabs_for_age(age_bracket):
        if income <= upper:
            return rate
    return OLD_SLABS[-1][1]
