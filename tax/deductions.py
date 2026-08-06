# FY 2024-25 / AY 2025-26 deduction caps. Change here for a new Finance Bill year.

# Standard deduction u/s 16(ia) applies to SALARY income only (never to
# business or professional income). Finance (No. 2) Act 2024 raised it to
# 75,000 for the new regime only -- the old regime remains at 50,000.
STANDARD_DEDUCTION_OLD = 50_000
STANDARD_DEDUCTION_NEW = 75_000

MAX_80C = 1_50_000
MAX_80CCD_1B = 50_000

MAX_80D_SELF_FAMILY = 25_000
MAX_80D_SELF_FAMILY_SENIOR = 50_000
MAX_80D_PARENTS = 25_000
MAX_80D_PARENTS_SENIOR = 50_000

MAX_SECTION_24 = 2_00_000

REBATE_87A_OLD_INCOME_LIMIT = 5_00_000
REBATE_87A_OLD_MAX = 12_500
REBATE_87A_NEW_INCOME_LIMIT = 7_00_000
REBATE_87A_NEW_MAX = 25_000

CESS_RATE = 0.04

PRESUMPTIVE_44AD_RATE_DIGITAL = 0.06
PRESUMPTIVE_44AD_RATE_CASH = 0.08

# Both presumptive schemes have a two-tier ceiling. The higher limit applies
# only when cash receipts are at most 5 percent of total receipts; otherwise
# the lower limit binds. Applying the higher figure unconditionally would let
# a cash-heavy business claim presumptive taxation it does not qualify for.
PRESUMPTIVE_CASH_PROPORTION_LIMIT = 0.05

PRESUMPTIVE_44AD_MAX_TURNOVER = 2_00_00_000
PRESUMPTIVE_44AD_MAX_TURNOVER_DIGITAL = 3_00_00_000

PRESUMPTIVE_44ADA_RATE = 0.50
PRESUMPTIVE_44ADA_MAX_RECEIPTS = 50_00_000
PRESUMPTIVE_44ADA_MAX_RECEIPTS_DIGITAL = 75_00_000


def compute_chapter_via_deductions(deductions: dict) -> dict:
    """Caps and totals the Chapter VI-A style deductions shared by the
    salaried (old regime) and business old-regime computations."""
    deductions = deductions or {}

    total_80c = min(deductions.get("total_80c", 0.0) or 0.0, MAX_80C)
    nps_additional = min(deductions.get("nps_additional", 0.0) or 0.0, MAX_80CCD_1B)

    self_cap = MAX_80D_SELF_FAMILY_SENIOR if deductions.get("self_senior_citizen") else MAX_80D_SELF_FAMILY
    health_insurance_self = min(deductions.get("health_insurance_self", 0.0) or 0.0, self_cap)

    parents_cap = MAX_80D_PARENTS_SENIOR if deductions.get("parents_senior_citizen") else MAX_80D_PARENTS
    health_insurance_parents = min(deductions.get("health_insurance_parents", 0.0) or 0.0, parents_cap)

    home_loan_interest = min(deductions.get("home_loan_interest", 0.0) or 0.0, MAX_SECTION_24)
    donations_80g = deductions.get("donations_80g", 0.0) or 0.0

    total = (
        total_80c
        + nps_additional
        + health_insurance_self
        + health_insurance_parents
        + home_loan_interest
        + donations_80g
    )

    return {
        "total_80c": total_80c,
        "nps_additional": nps_additional,
        "health_insurance_self": health_insurance_self,
        "health_insurance_parents": health_insurance_parents,
        "home_loan_interest": home_loan_interest,
        "donations_80g": donations_80g,
        "total": total,
    }
