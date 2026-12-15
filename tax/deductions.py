from tax.money import percent_of
from tax.policies import LEGACY, Policy

# Legacy imports retained for integrations.
# FY 2024-25 / AY 2025-26 deduction caps. Change here for a new Finance Bill year.

# Standard deduction u/s 16(ia) applies to SALARY income only (never to
# business or professional income). Finance (No. 2) Act 2024 raised it to
# 75,000 for the new regime only -- the old regime remains at 50,000.
STANDARD_DEDUCTION_OLD = LEGACY.limits.standard_old
STANDARD_DEDUCTION_NEW = LEGACY.limits.standard_new

MAX_80C = LEGACY.limits.investments
MAX_80CCD_1B = LEGACY.limits.additional_nps

MAX_80D_SELF_FAMILY = LEGACY.limits.health
MAX_80D_SELF_FAMILY_SENIOR = LEGACY.limits.senior_health
MAX_80D_PARENTS = LEGACY.limits.health
MAX_80D_PARENTS_SENIOR = LEGACY.limits.senior_health

MAX_SECTION_24 = LEGACY.limits.housing

# Section 16(iii). Professional tax is levied by states, which are barred by
# Article 276(2) of the Constitution from charging more than this in a year,
# so a larger figure on a payslip is an extraction error rather than a claim.
MAX_PROFESSIONAL_TAX = LEGACY.limits.professional

# Section 80TTA (savings bank interest) and 80TTB, which replaces it for a
# senior citizen and covers fixed deposit interest too. They are mutually
# exclusive: a senior citizen claims 80TTB and not 80TTA.
MAX_80TTA = LEGACY.limits.savings
MAX_80TTB = LEGACY.limits.deposits

# Section 80CCD(2), the employer's contribution to NPS. This is the one
# Chapter VI-A deduction that survives into the new regime, and leaving it out
# over-taxed every taxpayer whose employer contributes -- by up to 14% of
# salary. The ceiling is a percentage of salary, not a flat amount.
LIMIT_80CCD_2_NEW_REGIME = LEGACY.limits.enhanced
# Old regime: 14% for a central or state government employee, 10% otherwise.
LIMIT_80CCD_2_OLD_REGIME = LEGACY.limits.employer
LIMIT_80CCD_2_OLD_REGIME_GOVERNMENT = LEGACY.limits.enhanced

REBATE_87A_OLD_INCOME_LIMIT = LEGACY.old_rebate[0]
REBATE_87A_OLD_MAX = LEGACY.old_rebate[1]
REBATE_87A_NEW_INCOME_LIMIT = LEGACY.rebate[0]
REBATE_87A_NEW_MAX = LEGACY.rebate[1]

CESS_RATE = LEGACY.cess

PRESUMPTIVE_44AD_RATE_DIGITAL = LEGACY.limits.digital_rate
PRESUMPTIVE_44AD_RATE_CASH = LEGACY.limits.cash_rate

# Both presumptive schemes have a two-tier ceiling. The higher limit applies
# only when cash receipts are at most 5 percent of total receipts; otherwise
# the lower limit binds. Applying the higher figure unconditionally would let
# a cash-heavy business claim presumptive taxation it does not qualify for.
PRESUMPTIVE_CASH_PROPORTION_LIMIT = LEGACY.limits.cash_limit

PRESUMPTIVE_44AD_MAX_TURNOVER = LEGACY.limits.business
PRESUMPTIVE_44AD_MAX_TURNOVER_DIGITAL = LEGACY.limits.business_digital

PRESUMPTIVE_44ADA_RATE = LEGACY.limits.profession_rate
PRESUMPTIVE_44ADA_MAX_RECEIPTS = LEGACY.limits.profession
PRESUMPTIVE_44ADA_MAX_RECEIPTS_DIGITAL = LEGACY.limits.profession_digital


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
    policy: Policy = LEGACY,
) -> float:
    """Employer NPS contribution, capped at a percentage of salary."""
    contribution = max(0.0, employer_nps_contribution or 0.0)
    if contribution <= 0:
        return 0.0
    rate = policy.limits.enhanced if regime == "new" or government_employee else policy.limits.employer
    return min(contribution, percent_of(max(0.0, salary_for_limit or 0.0), rate))


def compute_chapter_via_deductions(deductions: dict, policy: Policy = LEGACY) -> dict:
    """Caps and totals the Chapter VI-A style deductions shared by the
    salaried (old regime) and business old-regime computations."""
    deductions = deductions or {}

    caps = policy.limits
    employee = deductions.get("employee_nps", 0.) or 0.
    salary = deductions.get("pension_salary", 0.)
    pension_limit = (percent_of(salary, caps.employee) if deductions.get("employed")
                     else percent_of(deductions.get("gross_income", 0.), caps.independent))
    base = (deductions.get("total_80c", 0.) or 0.) + (deductions.get("annuity", 0.) or 0.)
    employee_allowed = min(employee, pension_limit, max(0., caps.investments - base))
    total_80c = min(base + employee_allowed, caps.investments)
    nps_additional = min(deductions.get("nps_additional", 0.0) or 0.0, caps.additional_nps)

    self_cap = caps.senior_health if deductions.get("self_senior_citizen") else caps.health
    health_insurance_self = min(deductions.get("health_insurance_self", 0.0) or 0.0, self_cap)

    parents_cap = caps.senior_health if deductions.get("parents_senior_citizen") else caps.health
    health_insurance_parents = min(deductions.get("health_insurance_parents", 0.0) or 0.0, parents_cap)

    housing_cap = caps.other_housing if deductions.get("housing_category") == "other" else caps.housing
    home_loan_interest = min(deductions.get("home_loan_interest", 0.0) or 0.0, housing_cap)

    # 80TTA and 80TTB are alternatives, never both. A senior citizen gets the
    # larger 80TTB, which also covers deposit interest; everyone else gets
    # 80TTA on savings interest only.
    savings_interest = deductions.get("savings_interest", 0.0) or 0.0
    deposit_interest = deductions.get("deposit_interest", 0.0) or 0.0
    if deductions.get("self_senior_citizen"):
        interest_deduction = min(savings_interest + deposit_interest, caps.deposits)
        interest_section = "80TTB"
    else:
        interest_deduction = min(savings_interest, caps.savings)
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
        + interest_deduction
        + education_loan_interest
        + employer_nps
    )

    return {
        "total_80c": total_80c,
        "employee_nps": employee_allowed,
        "investments": total_80c,
        "nps_additional": nps_additional,
        "health_insurance_self": health_insurance_self,
        "health_insurance_parents": health_insurance_parents,
        "home_loan_interest": home_loan_interest,
        "education_loan_interest": education_loan_interest,
        "interest_deduction": interest_deduction,
        "interest_section": interest_section,
        "employer_nps": employer_nps,
        "total": total,
    }
