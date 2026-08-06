OLD_SLABS = [
    (2_50_000, 0.0),
    (5_00_000, 0.05),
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


def calculate_old_regime_tax(income: float) -> float:
    return _apply_slabs(income, OLD_SLABS)


def calculate_new_regime_tax(income: float) -> float:
    return _apply_slabs(income, NEW_SLABS)


def apply_rebate_87a(tax: float, income: float, regime: str) -> float:
    if regime == "old":
        limit, max_rebate = REBATE_87A_OLD_INCOME_LIMIT, REBATE_87A_OLD_MAX
    elif regime == "new":
        limit, max_rebate = REBATE_87A_NEW_INCOME_LIMIT, REBATE_87A_NEW_MAX
    else:
        raise ValueError(f"Unknown regime: {regime}")

    if income <= limit:
        return max(0.0, tax - min(tax, max_rebate))
    return tax


def apply_cess(tax: float) -> float:
    return tax * (1 + CESS_RATE)


def get_marginal_rate_old(income: float) -> float:
    for upper, rate in OLD_SLABS:
        if income <= upper:
            return rate
    return OLD_SLABS[-1][1]
