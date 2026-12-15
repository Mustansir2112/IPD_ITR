from tax.policies import LEGACY, Policy

# Section 44ADA specified professions (those listed under Section 44AA(1)).
_44ADA_SPECIFIED_PROFESSIONS = {
    "legal", "medical", "engineering", "architecture", "accountancy",
    "technical_consultancy", "interior_decoration", "authorized_representative",
    "film_artist", "company_secretary", "it_professional",
}

# Section 44AD(6) excludes anyone carrying on a profession referred to in
# Section 44AA(1), plus commission, brokerage and agency businesses. The
# individual professions must be listed here, not just the generic
# "professional" label: without them a doctor whose receipts exceed the 44ADA
# ceiling of 75 lakh would fall through to 44AD and be taxed at 6 to 8 percent
# of turnover instead of being required to maintain books.
_44AD_INELIGIBLE_TYPES = {
    "professional", "commission_agent", "lottery_agent", "insurance_agent",
    "transporter",  # covered by Section 44AE instead
} | _44ADA_SPECIFIED_PROFESSIONS


def _mostly_digital(gross_receipts: float, cash_receipts, policy: Policy = LEGACY) -> bool:
    """True when cash is at most 5 percent of receipts, which is the condition
    for the higher turnover ceiling under both schemes. When the split is not
    known the answer is False: the higher limit is a concession that has to be
    demonstrated, and assuming it would grant eligibility that may not exist."""
    if cash_receipts is None or not gross_receipts:
        return False
    return (cash_receipts / gross_receipts) <= policy.limits.cash_limit


def _in_lakh(amount: float) -> str:
    return f"₹{amount / 1_00_000:,.0f} lakh"


def check_44ad_eligibility(
    gross_receipts: float, business_type: str, cash_receipts=None, policy: Policy = LEGACY, resident: bool = True
) -> dict:
    if not resident:
        return {"eligible": False, "reason": "Only eligible residents can use this method."}
    if business_type in _44AD_INELIGIBLE_TYPES:
        return {"eligible": False, "reason": f"'{business_type}' is not eligible for Section 44AD"}

    limit = (
        policy.limits.business_digital
        if _mostly_digital(gross_receipts, cash_receipts, policy)
        else policy.limits.business
    )
    if (gross_receipts or 0.0) > limit:
        return {
            "eligible": False,
            "reason": f"Turnover exceeds the {_in_lakh(limit)} limit for Section 44AD"
                      + ("" if limit == policy.limits.business_digital else
                         " (the higher limit needs cash receipts of 5% or less)"),
        }
    return {"eligible": True, "reason": None}


def check_44ada_eligibility(
    gross_receipts: float, business_type: str, cash_receipts=None, policy: Policy = LEGACY, resident: bool = True
) -> dict:
    if not resident:
        return {"eligible": False, "reason": "Only eligible residents can use this method."}
    if business_type not in _44ADA_SPECIFIED_PROFESSIONS:
        return {"eligible": False, "reason": f"'{business_type}' is not a specified profession under Section 44ADA"}

    limit = (
        policy.limits.profession_digital
        if _mostly_digital(gross_receipts, cash_receipts, policy)
        else policy.limits.profession
    )
    if (gross_receipts or 0.0) > limit:
        return {
            "eligible": False,
            "reason": f"Gross receipts exceed the {_in_lakh(limit)} limit for Section 44ADA"
                      + ("" if limit == policy.limits.profession_digital else
                         " (the higher limit needs cash receipts of 5% or less)"),
        }
    return {"eligible": True, "reason": None}


def compute_presumptive_income_44ad(digital_receipts: float, cash_receipts: float, policy: Policy = LEGACY) -> float:
    return (digital_receipts or 0.0) * policy.limits.digital_rate + (cash_receipts or 0.0) * policy.limits.cash_rate


def compute_presumptive_income_44ada(gross_receipts: float, policy: Policy = LEGACY) -> float:
    return (gross_receipts or 0.0) * policy.limits.profession_rate


def compute_business_tax_old_regime(
    business_income: float,
    deductions: dict,
    tds_paid: float,
    advance_tax: float = 0.0,
    capital_gains: dict | None = None,
    age_bracket: str | None = None,
    policy: Policy = LEGACY, resident: bool = True,
) -> dict:
    """Business income under the old regime.

    Delegates to the salaried computation with no salary and the business
    profit as other income. The two used to be separate copies of the same
    slab-rebate-cess sequence, and the copy here silently missed every fix made
    to the other one -- surcharge above 50 lakh, marginal relief, the age-based
    exemption, and the rule that capital gains sit outside the slab base. A
    business owner earning 68 lakh was paying no surcharge at all.

    Salary, where a mixed taxpayer has any, is added by the caller net of the
    section 16 deductions that apply to it, since those never attach to
    business profit.
    """
    from tax.regimes import compute_old_regime

    return compute_old_regime(
        policy=policy, resident=resident, gross_salary=0.0,
        basic_salary=0.0,
        hra_received=0.0,
        rent_paid_monthly=0.0,
        rent_city_type="non-metro",
        professional_tax=0.0,
        deductions=deductions,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=business_income,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
    )


def compute_business_tax_new_regime(
    business_income: float,
    tds_paid: float,
    advance_tax: float = 0.0,
    capital_gains: dict | None = None,
    age_bracket: str | None = None,
    policy: Policy = LEGACY, resident: bool = True,
) -> dict:
    """Business income under section 115BAC. No Chapter VI-A at all."""
    from tax.regimes import compute_new_regime

    return compute_new_regime(
        policy=policy, resident=resident, gross_salary=0.0,
        professional_tax=0.0,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=business_income,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
    )
