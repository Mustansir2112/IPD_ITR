"""Surcharge on income tax, with marginal relief. FY 2024-25 / AY 2025-26.

Surcharge was absent from this engine entirely, so every return above
Rs 50,00,000 of total income was under-computed -- by Rs 1,08,000 at Rs 60 lakh
under the old regime, and by far more higher up. It is not a rounding detail:
at the top band it is more than a third of the tax again.

Three rules make it more than a multiplication:

1. The rate steps at 50L / 1Cr / 2Cr / 5Cr, and the NEW regime is capped at
   25% -- section 115BAC(1A) does not carry the 37% band, which is why the
   maximum marginal rate differs between the regimes (42.744% vs 39%).

2. Tax on capital gains under sections 111A, 112 and 112A never bears more
   than 15% surcharge, whatever the taxpayer's total income. So the surcharge
   has to be applied to two pots at two different rates.

3. Marginal relief caps the jump at each threshold: crossing 50,00,000 by one
   rupee cannot cost more than that one rupee in extra tax. Without it, income
   of Rs 50,00,001 would pay roughly Rs 1.31 lakh more than income of
   Rs 50,00,000.
"""

# (threshold above which the rate applies, rate). Ordered high to low so the
# first match is the binding one.
_BANDS_OLD: list[tuple[int, float]] = [
    (5_00_00_000, 0.37),
    (2_00_00_000, 0.25),
    (1_00_00_000, 0.15),
    (50_00_000, 0.10),
]

# Section 115BAC(1A) omits the 37% band; 25% is the ceiling under the new
# regime. Everything below that step is identical to the old regime.
_BANDS_NEW: list[tuple[int, float]] = [
    (2_00_00_000, 0.25),
    (1_00_00_000, 0.15),
    (50_00_000, 0.10),
]

# Proviso to section 2 of the Finance Act: surcharge on the tax attributable to
# income under sections 111A, 112 and 112A is limited to this rate.
MAX_SURCHARGE_ON_SPECIAL_RATE_INCOME = 0.15


def _bands(regime: str) -> list[tuple[int, float]]:
    if regime == "old":
        return _BANDS_OLD
    if regime == "new":
        return _BANDS_NEW
    raise ValueError(f"Unknown regime: {regime}")


def surcharge_rate(total_income: float, regime: str) -> float:
    """The surcharge rate for a total income, before any cap or relief."""
    for threshold, rate in _bands(regime):
        if total_income > threshold:
            return rate
    return 0.0


def band_threshold_crossed(total_income: float, regime: str) -> tuple[float, float]:
    """The threshold this income has crossed, and the rate that applied just
    below it. Marginal relief is measured from that point."""
    bands = _bands(regime)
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
    rate = surcharge_rate(total_income, regime)
    if rate <= 0:
        return {
            "surcharge_rate": 0.0,
            "surcharge_before_relief": 0.0,
            "marginal_relief": 0.0,
            "surcharge": 0.0,
        }

    special_rate = min(rate, MAX_SURCHARGE_ON_SPECIAL_RATE_INCOME)
    surcharge = (
        max(0.0, tax_on_normal_income) * rate
        + max(0.0, tax_on_special_rate_income) * special_rate
    )

    relief = 0.0
    if tax_at_threshold is not None:
        threshold, previous_rate = band_threshold_crossed(total_income, regime)
        excess_income = total_income - threshold
        # The tax at the threshold itself already carries the surcharge of the
        # band below -- at 1 crore that is 10%, not nil. Comparing against an
        # unsurcharged figure would hand out relief that is not due.
        tax_at_threshold_with_surcharge = tax_at_threshold * (1 + previous_rate)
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
