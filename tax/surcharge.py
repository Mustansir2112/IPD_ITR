"""Surcharge is calculated after rebate and before cess."""
from tax.policies import LEGACY, Policy, Bands


def _bands(regime: str, policy: Policy) -> Bands:
    if regime not in ("old", "new"):
        raise ValueError(f"Unknown regime: {regime}")
    return policy.surcharge if regime == "old" else policy.surcharge[1:]


def surcharge_rate(total_income: float, regime: str, policy: Policy = LEGACY) -> float:
    """The surcharge rate for a total income, before any cap or relief."""
    for threshold, rate in _bands(regime, policy):
        if total_income > threshold:
            return rate
    return 0.0


def band_threshold_crossed(total_income: float, regime: str, policy: Policy = LEGACY) -> tuple[float, float]:
    """The threshold this income has crossed, and the rate that applied just
    below it. Marginal relief is measured from that point."""
    bands = _bands(regime, policy)
    for index, (threshold, _rate) in enumerate(bands):
        if total_income > threshold:
            # Bands are ordered high to low, so the next entry is the band below.
            previous_rate = bands[index + 1][1] if index + 1 < len(bands) else 0.0
            return float(threshold), previous_rate
    return 0.0, 0.0


def compute_surcharge(
    total_income: float,
    tax_on_normal_income: float,
    tax_on_special_rate_income: float,
    regime: str,
    tax_at_threshold: float | None = None,
    policy: Policy = LEGACY,
    special_at_threshold: float = 0.,
    rate_base: float | None = None,
) -> dict:
    """Surcharge and marginal relief on a computed tax.

    tax_on_special_rate_income is the tax on capital gains charged under
    sections 111A / 112 / 112A, which is surcharged at no more than 15%.

    tax_at_threshold is the total tax (before surcharge and cess) the taxpayer
    would have borne at exactly the threshold they crossed. Marginal relief
    cannot be computed without it, because the comparison is against the tax at
    that threshold and not against zero. The caller owns the slab function, so
    it supplies the figure; when it is omitted no relief is applied, which errs
    towards over-stating tax rather than under-stating it.
    """
    base = total_income if rate_base is None else rate_base
    rate = surcharge_rate(base, regime, policy)
    if rate <= 0:
        return {
            "surcharge_rate": 0.0,
            "surcharge_before_relief": 0.0,
            "marginal_relief": 0.0,
            "surcharge": 0.0,
        }

    special_rate = min(rate, policy.special_cap)
    surcharge = (
        max(0.0, tax_on_normal_income) * rate
        + max(0.0, tax_on_special_rate_income) * special_rate
    )

    relief = 0.0
    if tax_at_threshold is not None:
        threshold, previous_rate = band_threshold_crossed(base, regime, policy)
        excess_income = total_income - threshold
        # The tax at the threshold itself already carries the surcharge of the
        # band below -- at 1 crore that is 10%, not nil. Comparing against an
        # unsurcharged figure would hand out relief that is not due.
        tax_at_threshold_with_surcharge = (tax_at_threshold * (1 + previous_rate)
                                           - special_at_threshold * max(0, previous_rate - policy.special_cap))
        total_here = tax_on_normal_income + tax_on_special_rate_income + surcharge
        excess_tax = total_here - tax_at_threshold_with_surcharge
        if excess_tax > excess_income:
            relief = excess_tax - excess_income
            # Relief only ever cancels surcharge; it cannot reduce the tax
            # itself below what the slabs charge.
            relief = min(relief, surcharge)

    return {
        "surcharge_rate": rate,
        "surcharge_before_relief": surcharge,
        "marginal_relief": relief,
        "surcharge": max(0.0, surcharge - relief),
    }
