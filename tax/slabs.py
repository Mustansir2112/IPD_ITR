"""Slab rates and the Section 87A rebate. FY 2024-25 / AY 2025-26."""

# The old regime's basic exemption depends on age, which the engine previously
# ignored: every taxpayer was charged from 2,50,000 up. A super senior citizen
# was therefore over-taxed by 12,500 of tax on the 2.5 lakh of income that is
# exempt for them. The new regime has a single 3,00,000 exemption for everyone.
OLD_SLABS = [
    (2_50_000, 0.0),
    (5_00_000, 0.05),
    (10_00_000, 0.20),
    (float("inf"), 0.30),
]

OLD_SLABS_SENIOR = [           # 60 to 79 years
    (3_00_000, 0.0),
    (5_00_000, 0.05),
    (10_00_000, 0.20),
    (float("inf"), 0.30),
]

OLD_SLABS_SUPER_SENIOR = [     # 80 years and above
    (5_00_000, 0.0),
    (10_00_000, 0.20),
    (float("inf"), 0.30),
]

NEW_SLABS = [
    (3_00_000, 0.0),
    (7_00_000, 0.05),
    (10_00_000, 0.10),
    (12_00_000, 0.15),
    (15_00_000, 0.20),
    (float("inf"), 0.30),
]

REBATE_87A_OLD_INCOME_LIMIT = 5_00_000
REBATE_87A_OLD_MAX = 12_500
REBATE_87A_NEW_INCOME_LIMIT = 7_00_000
REBATE_87A_NEW_MAX = 25_000

CESS_RATE = 0.04

AGE_BRACKETS = ("below_60", "senior", "super_senior")


def old_slabs_for_age(age_bracket: str | None) -> list:
    if age_bracket == "super_senior":
        return OLD_SLABS_SUPER_SENIOR
    if age_bracket == "senior":
        return OLD_SLABS_SENIOR
    return OLD_SLABS


def _apply_slabs(income: float, slabs: list) -> float:
    if income <= 0:
        return 0.0
    tax = 0.0
    lower = 0.0
    for upper, rate in slabs:
        if income <= lower:
            break
        tax += (min(income, upper) - lower) * rate
        lower = upper
    return tax


def calculate_old_regime_tax(income: float, age_bracket: str | None = None) -> float:
    return _apply_slabs(income, old_slabs_for_age(age_bracket))


def calculate_new_regime_tax(income: float) -> float:
    return _apply_slabs(income, NEW_SLABS)


def apply_rebate_87a(
    tax: float,
    income: float,
    regime: str,
    total_income: float | None = None,
) -> float:
    """Returns the tax remaining after the Section 87A rebate.

    `income` is the income taxed at slab rates, which is what the rebate is
    computed against. `total_income` is the taxpayer's whole income including
    capital gains charged at special rates: eligibility is tested on that, not
    on the slab portion alone. Without the distinction, someone with 3 lakh of
    salary and 10 lakh of long-term capital gains was granted the rebate on the
    strength of the 3 lakh, even though their total income is 13 lakh and no
    rebate is due at all.

    The rebate is never allowed against tax on capital gains under sections
    111A and 112A, which is why only the slab tax is passed in as `tax`.
    """
    if regime == "old":
        limit, max_rebate = REBATE_87A_OLD_INCOME_LIMIT, REBATE_87A_OLD_MAX
    elif regime == "new":
        limit, max_rebate = REBATE_87A_NEW_INCOME_LIMIT, REBATE_87A_NEW_MAX
    else:
        raise ValueError(f"Unknown regime: {regime}")

    tested = income if total_income is None else total_income

    if tested <= limit:
        return max(0.0, tax - min(tax, max_rebate))

    # Marginal relief, new regime only. Crossing 7,00,000 by a rupee would
    # otherwise cost about 25,000 in tax, so the law caps the liability at the
    # amount by which income exceeds the threshold. It runs out around
    # 7,27,777, where ordinary tax becomes the smaller of the two. The old
    # regime has no equivalent -- its 5,00,000 rebate is a genuine cliff, which
    # is exactly why n10_optimize advises taxpayers sitting just above it.
    if regime == "new":
        excess = tested - limit
        if tax > excess:
            return max(0.0, excess)

    return tax


def apply_cess(tax: float) -> float:
    return tax * (1 + CESS_RATE)


def get_marginal_rate_old(income: float, age_bracket: str | None = None) -> float:
    for upper, rate in old_slabs_for_age(age_bracket):
        if income <= upper:
            return rate
    return OLD_SLABS[-1][1]
