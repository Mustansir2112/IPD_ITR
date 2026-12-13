# FY 2026-27 / AY 2026-27 deduction caps. Change here for a new Finance Bill year.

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

# Section 16(iii). Professional tax is levied by states, which are barred by
# Article 276(2) of the Constitution from charging more than this in a year,
# so a larger figure on a payslip is an extraction error rather than a claim.
MAX_PROFESSIONAL_TAX = 2_500

# Section 80TTA (savings bank interest) and 80TTB, which replaces it for a
# senior citizen and covers fixed deposit interest too. They are mutually
# exclusive: a senior citizen claims 80TTB and not 80TTA.
MAX_80TTA = 10_000
MAX_80TTB = 50_000

# Section 80CCD(2), the employer's contribution to NPS. This is the one
# Chapter VI-A deduction that survives into the new regime, and leaving it out
# over-taxed every taxpayer whose employer contributes -- by up to 14% of
# salary. The ceiling is a percentage of salary, not a flat amount.
LIMIT_80CCD_2_NEW_REGIME = 0.14
# Old regime: 14% for a central or state government employee, 10% otherwise.
LIMIT_80CCD_2_OLD_REGIME = 0.10
LIMIT_80CCD_2_OLD_REGIME_GOVERNMENT = 0.14

REBATE_87A_OLD_INCOME_LIMIT = 5_00_000
REBATE_87A_OLD_MAX = 12_500
REBATE_87A_NEW_INCOME_LIMIT = 12_00_000
REBATE_87A_NEW_MAX = 60_000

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


def standard_deduction_allowed(salary_income: float, cap: float) -> float:
    """Section 16(ia) allows the LOWER of the cap and the salary itself.

    Deducting a flat 50,000 from a 30,000 salary invented a 20,000 loss that
    was then set against other income. It also meant a business taxpayer with
    no salary at all had a standard deduction applied to their business
    profits, which section 16 does not permit at all.
    """
    return max(0.0, min(float(cap), max(0.0, salary_income or 0.0)))


def compute_80ccd_2(
    employer_nps_contribution: float,
    salary_for_limit: float,
    regime: str,
    government_employee: bool = False,
) -> float:
    """Employer NPS contribution, capped at a percentage of salary."""
    contribution = max(0.0, employer_nps_contribution or 0.0)
    if contribution <= 0:
        return 0.0
    if regime == "new":
        rate = LIMIT_80CCD_2_NEW_REGIME
    else:
        rate = (
            LIMIT_80CCD_2_OLD_REGIME_GOVERNMENT if government_employee
            else LIMIT_80CCD_2_OLD_REGIME
        )
    return min(contribution, rate * max(0.0, salary_for_limit or 0.0))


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

    # 80TTA and 80TTB are alternatives, never both. A senior citizen gets the
    # larger 80TTB, which also covers deposit interest; everyone else gets
    # 80TTA on savings interest only.
    savings_interest = deductions.get("savings_interest", 0.0) or 0.0
    deposit_interest = deductions.get("deposit_interest", 0.0) or 0.0
    if deductions.get("self_senior_citizen"):
        interest_deduction = min(savings_interest + deposit_interest, MAX_80TTB)
        interest_section = "80TTB"
    else:
        interest_deduction = min(savings_interest, MAX_80TTA)
        interest_section = "80TTA"

    # Section 80E, interest on an education loan. It was being collected by the
    # discovery conversation and then read by nothing at all, so a taxpayer who
    # answered the question got no deduction for it. There is no monetary cap;
    # the limit is that it runs for eight assessment years.
    education_loan_interest = max(0.0, deductions.get("education_loan_interest", 0.0) or 0.0)

    employer_nps = max(0.0, deductions.get("employer_nps_deductible", 0.0) or 0.0)

    total = (
        total_80c
        + nps_additional
        + health_insurance_self
        + health_insurance_parents
        + home_loan_interest
        + donations_80g
        + interest_deduction
        + education_loan_interest
        + employer_nps
    )

    return {
        "total_80c": total_80c,
        "nps_additional": nps_additional,
        "health_insurance_self": health_insurance_self,
        "health_insurance_parents": health_insurance_parents,
        "home_loan_interest": home_loan_interest,
        "donations_80g": donations_80g,
        "education_loan_interest": education_loan_interest,
        "interest_deduction": interest_deduction,
        "interest_section": interest_section,
        "employer_nps": employer_nps,
        "total": total,
    }
