from graph.state import ITRState
from tax.business import compute_business_tax_new_regime, compute_business_tax_old_regime
from tax.capital_gains import compute_total_capital_gains_tax
from tax.deductions import CESS_RATE, STANDARD_DEDUCTION_NEW, STANDARD_DEDUCTION_OLD

_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}

# ITR-4 (Sugam) is only available while total income stays within 50 lakh.
ITR4_INCOME_CEILING = 50_00_000


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return 0.0
    return 0.0


def _apply_capital_gains(breakdown: dict, cg_tax: float) -> dict:
    if cg_tax <= 0:
        breakdown["capital_gains_tax"] = 0.0
        return breakdown
    cg_cess = cg_tax * CESS_RATE
    breakdown["capital_gains_tax"] = cg_tax
    breakdown["cess"] = breakdown["cess"] + cg_cess
    breakdown["total_tax_liability"] = breakdown["total_tax_liability"] + cg_tax + cg_cess
    breakdown["net_payable_or_refund"] = (
        breakdown["total_tax_liability"]
        - breakdown["tds_already_paid"]
        - breakdown["advance_tax_paid"]
    )
    return breakdown


def compute_business_tax(state: ITRState) -> dict:
    """Computes both regimes for a business or professional taxpayer.

    A mixed taxpayer earns salary as well, so salary income is added on top of
    business income. The standard deduction under Section 16(ia) applies only
    to the salary component -- business income never attracts it.
    """
    audit = list(state.get("audit_trail") or [])

    profile = state.get("deduction_profile") or {}
    form16 = state.get("form16_partb") or {}
    form26as = state.get("form26as") or {}

    presumptive_eligible = bool(state.get("presumptive_eligible"))
    presumptive_income = _num(state.get("presumptive_income"))
    net_profit = _num(state.get("net_profit"))

    if presumptive_eligible and presumptive_income > 0:
        business_income = presumptive_income
        basis = "presumptive"
    else:
        business_income = net_profit
        basis = "actual net profit"

    salary_gross = _num(form16.get("gross_salary"))
    professional_tax = _num(form16.get("professional_tax"))

    # Standard deduction is a salary deduction, so it only exists when there is
    # salary income, and its value differs between the regimes.
    salary_old = max(0.0, salary_gross - STANDARD_DEDUCTION_OLD - professional_tax) if salary_gross > 0 else 0.0
    salary_new = max(0.0, salary_gross - STANDARD_DEDUCTION_NEW) if salary_gross > 0 else 0.0

    deductions = {
        "total_80c": _num(profile.get("total_80c")),
        "nps_additional": _num(profile.get("nps_additional")),
        "health_insurance_self": _num(profile.get("health_insurance_self")),
        "health_insurance_parents": _num(profile.get("health_insurance_parents")),
        "self_senior_citizen": bool(profile.get("self_senior_citizen")),
        "parents_senior_citizen": bool(profile.get("parents_senior_citizen")),
        "home_loan_interest": _num(profile.get("home_loan_interest")),
        "donations_80g": _num(profile.get("donations_80g")),
    }

    tds_paid = _num(form26as.get("total_tds_salary")) + _num(form26as.get("total_tds_non_salary"))
    advance_tax = _num(form26as.get("advance_tax_paid")) + _num(
        form26as.get("self_assessment_tax_paid")
    )

    old_regime = compute_business_tax_old_regime(
        business_income=business_income + salary_old,
        deductions=deductions,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
    )
    new_regime = compute_business_tax_new_regime(
        business_income=business_income + salary_new,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
    )

    capital_gains = {
        k: _num(v)
        for k, v in (state.get("capital_gains") or {}).items()
        if k not in _SCORER_KEYS
    }
    cg_tax = compute_total_capital_gains_tax(capital_gains)["total_capital_gains_tax"]
    old_regime = _apply_capital_gains(old_regime, cg_tax)
    new_regime = _apply_capital_gains(new_regime, cg_tax)

    # ITR form for the business track is decided here rather than in
    # n05_select_form: that node only knows about ITR-1 and ITR-2, and the
    # business track never routes through it, so without this the return would
    # be filed with no form type at all.
    #
    # ITR-4 (Sugam) covers presumptive income where total income stays within
    # 50 lakh; anything else on this track needs ITR-3.
    total_income = business_income + max(salary_old, salary_new)
    has_capital_gains = any(_num(v) > 0 for k, v in capital_gains.items())
    if presumptive_eligible and total_income <= ITR4_INCOME_CEILING and not has_capital_gains:
        itr_form_type = "ITR-4"
        form_reason = f"presumptive income within the {ITR4_INCOME_CEILING:,} ceiling"
    else:
        itr_form_type = "ITR-3"
        form_reason = (
            "capital gains present" if has_capital_gains
            else "income exceeds the ITR-4 ceiling" if total_income > ITR4_INCOME_CEILING
            else "income is not declared on a presumptive basis"
        )

    audit.append(f"nb04_compute_business: {itr_form_type} selected -- {form_reason}")
    audit.append(
        f"nb04_compute_business: business income {business_income:,.0f} ({basis})"
        + (f" plus salary {salary_gross:,.0f}" if salary_gross > 0 else "")
    )
    audit.append(
        "nb04_compute_business: OLD taxable {:,.0f} liability {:,.0f} | "
        "NEW taxable {:,.0f} liability {:,.0f}".format(
            old_regime["taxable_income"], old_regime["total_tax_liability"],
            new_regime["taxable_income"], new_regime["total_tax_liability"],
        )
    )

    return {
        "old_regime": old_regime,
        "new_regime": new_regime,
        "itr_form_type": itr_form_type,
        "audit_trail": audit,
        "current_phase": "computation_done",
    }
