from graph.nodes._income import (
    derive_advance_tax,
    derive_gross_salary,
    derive_other_income,
    derive_tds,
)
from graph.state import ITRState
from tax.business import compute_business_tax_new_regime, compute_business_tax_old_regime
from tax.capital_gains import normalise_capital_gains
from tax.deductions import (
    MAX_PROFESSIONAL_TAX,
    PRESUMPTIVE_44AD_RATE_CASH,
    STANDARD_DEDUCTION_NEW,
    STANDARD_DEDUCTION_OLD,
    standard_deduction_allowed,
)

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
    gross_receipts = _num(state.get("gross_receipts"))

    raw_net_profit = state.get("net_profit")
    net_profit_known = isinstance(raw_net_profit, (int, float)) and not isinstance(
        raw_net_profit, bool
    )
    net_profit = _num(raw_net_profit)

    if presumptive_eligible and presumptive_income > 0:
        business_income = presumptive_income
        basis = "presumptive"
    elif net_profit_known and net_profit > 0:
        business_income = net_profit
        basis = "actual net profit"
    elif net_profit_known and net_profit <= 0:
        # A declared loss is not an absence of information. Estimating 8% of
        # turnover here would tax a business that lost money -- turnover of
        # 45 lakh with a 2 lakh loss would have been taxed on 3.6 lakh.
        # Business income is nil; the loss itself is carried forward outside
        # this return.
        business_income = 0.0
        basis = "a business loss was declared, so business income is nil"
    elif gross_receipts > 0:
        # Receipts are known but profit is genuinely absent -- a P&L that listed
        # turnover without a profit line, say. The 8% cash rate under 44AD is
        # the conservative choice because it assumes the worse of the two
        # presumptive rates, and the taxpayer is told the figure is an estimate.
        business_income = gross_receipts * PRESUMPTIVE_44AD_RATE_CASH
        basis = "estimated at 8% of receipts (no profit figure found)"
    else:
        business_income = 0.0
        basis = "unknown"

    # Salary only, never the bank estimate: on this track a bank statement's
    # estimated annual gross IS the business turnover, so allowing that fallback
    # counted the same money twice -- 12 lakh of profit plus a 45 lakh bank
    # estimate produced a 56.5 lakh income.
    salary_gross, _salary_source = derive_gross_salary(state, allow_bank_estimate=False)
    professional_tax = _num(form16.get("professional_tax"))

    # Standard deduction is a salary deduction, so it only exists when there is
    # salary income, and its value differs between the regimes.
    prof_tax = min(max(0.0, professional_tax), MAX_PROFESSIONAL_TAX)
    salary_old = max(
        0.0,
        salary_gross
        - standard_deduction_allowed(salary_gross, STANDARD_DEDUCTION_OLD)
        - prof_tax,
    )
    salary_new = max(
        0.0, salary_gross - standard_deduction_allowed(salary_gross, STANDARD_DEDUCTION_NEW)
    )

    deductions = {
        "total_80c": _num(profile.get("total_80c")),
        "nps_additional": _num(profile.get("nps_additional")),
        "health_insurance_self": _num(profile.get("health_insurance_self")),
        "health_insurance_parents": _num(profile.get("health_insurance_parents")),
        "self_senior_citizen": bool(profile.get("self_senior_citizen")),
        "parents_senior_citizen": bool(profile.get("parents_senior_citizen")),
        "home_loan_interest": _num(profile.get("home_loan_interest")),
        "donations_80g": _num(profile.get("donations_80g")),
        "savings_interest": _num(profile.get("savings_interest")),
        "deposit_interest": _num(profile.get("deposit_interest")),
    }

    capital_gains = normalise_capital_gains(state.get("capital_gains") or {})
    age_bracket = profile.get("age_bracket") or (
        "senior" if profile.get("self_senior_citizen") else "below_60"
    )

    # Same 26AS-first, Form 16 fallback rule as the salaried track, plus any
    # non-salary TDS the business had deducted at source.
    tds_paid, _tds_source, _cross_verified = derive_tds(state)
    tds_paid += _num(form26as.get("total_tds_non_salary"))
    advance_tax = derive_advance_tax(state)

    other_income = derive_other_income(profile)

    old_regime = compute_business_tax_old_regime(
        business_income=business_income + salary_old + other_income,
        deductions=deductions,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
    )
    new_regime = compute_business_tax_new_regime(
        business_income=business_income + salary_new + other_income,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
    )

    # Report the section 16(ia) deduction actually applied to the salary half.
    # It is subtracted above, before the regime is called, so the regime has no
    # way to know it happened and reported nil -- which the results page and
    # the summary PDF then showed to a taxpayer who had in fact received it.
    old_regime["standard_deduction"] = standard_deduction_allowed(
        salary_gross, STANDARD_DEDUCTION_OLD
    )
    new_regime["standard_deduction"] = standard_deduction_allowed(
        salary_gross, STANDARD_DEDUCTION_NEW
    )
    old_regime["professional_tax"] = prof_tax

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

    flags = list(state.get("validation_flags") or [])
    # Test whether income was FOUND, not whether it came out positive. A
    # declared loss is complete information and its return is perfectly
    # filable -- that is how the loss gets carried forward -- but it lands on
    # business_income == 0 just like a document we could not read, so testing
    # the figure told a loss-making business their return was unfilable.
    if basis == "unknown" and salary_gross <= 0:
        # Producing a confident-looking nil return here is the failure mode
        # that started this: the taxpayer sees zeroes and no explanation.
        flags.append({
            "field": "business_income",
            "issue": (
                "No business income could be read from the documents provided, so "
                "this return shows nil income. Check that the profit and loss "
                "statement uploaded contains a turnover or net profit figure."
            ),
            "severity": "error",
        })
        audit.append("nb04_compute_business: no income determined, return flagged unfilable")
    elif business_income <= 0 and salary_gross <= 0:
        # A real loss. Worth saying out loud, because nil tax on a nil income
        # looks identical to a failed extraction unless we explain it.
        flags.append({
            "field": "business_income",
            "issue": (
                f"Your business declared a loss, so business income is nil and no "
                f"tax is payable on it. File this return to carry the loss forward "
                f"against future business profits."
            ),
            "severity": "info",
        })
        audit.append("nb04_compute_business: declared loss, return is filable with nil income")
    elif basis.startswith("estimated"):
        flags.append({
            "field": "business_income",
            "issue": (
                f"Net profit was not stated in the documents, so income was estimated "
                f"at 8% of receipts ({business_income:,.0f}) under Section 44AD. "
                f"Provide a profit and loss statement with a net profit figure for an "
                f"exact computation."
            ),
            "severity": "warning",
        })

    return {
        "old_regime": old_regime,
        "new_regime": new_regime,
        "itr_form_type": itr_form_type,
        "validation_flags": flags,
        "audit_trail": audit,
        "current_phase": "computation_done",
    }
