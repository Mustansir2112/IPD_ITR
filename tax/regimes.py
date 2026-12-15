"""Compute both regimes from a selected, immutable policy."""
from decimal import Decimal
from math import isfinite
from tax.capital_gains import compute_total_capital_gains_tax, slab_taxed_gains
from tax.deductions import compute_80ccd_2, compute_chapter_via_deductions, standard_deduction_allowed
from tax.donations import donation_deduction
from tax.hra import calculate_hra_exemption
from tax.money import round_to_ten
from tax.policies import LEGACY, Policy
from tax.slabs import rebate_parts, slab_breakdown
from tax.surcharge import band_threshold_crossed, compute_surcharge


def _check(*amounts) -> None:
    for value in amounts:
        if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 10**14:
            raise ValueError("Amounts must be finite, non-negative numbers.")


def _finalise(
    *,
    policy: Policy,
    resident: bool,
    tcs: float,
    self_assessment: float,
    regime: str,
    age_bracket: str | None,
    gross_total_income: float,
    total_deductions: float,
    capital_gains: dict,
    tds_paid: float,
    advance_tax: float,
    extra: dict | None = None,
) -> dict:
    """Shared tail of both regimes: rebate, surcharge, relief, cess."""
    # Short-term gains outside section 111A -- property, debt funds, anything
    # under section 50AA -- are ordinary income taxed at slab rates. They were
    # extracted and then dropped, so the income never appeared in the return.
    # They belong in gross total income, before Chapter VI-A, because unlike
    # 111A/112A gains they ARE reduced by those deductions.
    gross_total_income = gross_total_income + slab_taxed_gains(capital_gains or {})
    taxable_income = max(0.0, gross_total_income - total_deductions)

    # Chapter VI-A deductions cannot be set against gains charged under 111A or
    # 112A, so the gains are never reduced by them -- only the slab income is.
    # Any part of the basic exemption the slab income did not use may go
    # against those gains, and capital_gains.py spends it on the dearest ones.
    slabs = policy.slabs(regime, age_bracket, resident)
    cg = compute_total_capital_gains_tax(
        capital_gains or {}, max(0., slabs[0][0] - taxable_income), resident, policy
    )
    capital_gains_tax = cg["total_capital_gains_tax"]
    special_income = cg["total_gains"]


    # Total income for rate and rebate purposes includes the gains.
    total_income = round_to_ten(round(taxable_income + special_income, 8))
    taxable_income = max(0.0, total_income - special_income)
    bands = slab_breakdown(taxable_income, slabs)
    tax_on_income = sum((row["tax"] for row in bands), 0.0)

    regular, rebate_relief = rebate_parts(policy, regime, resident, total_income,
                                           tax_on_income, capital_gains_tax, cg["equity_ltcg_tax"])
    rebate_87a = regular + rebate_relief
    tax_after_rebate = max(0., tax_on_income - rebate_87a)
    capital_gains_tax -= max(0., rebate_87a - tax_on_income)

    def tax_at(threshold: float) -> float:
        slab_part = max(0.0, threshold - special_income)
        return sum(row["tax"] for row in slab_breakdown(slab_part, slabs)) + capital_gains_tax

    # The enhanced bands above 2/5 crore exclude protected gains, while
    # the 50 lakh and 1 crore tests use total income.
    rate_base = total_income
    if policy.enhanced_surcharge_excludes_gains:
        enhanced = [limit for limit, rate in policy.surcharge if rate > policy.special_cap]
        for limit in sorted(enhanced, reverse=True):
            if taxable_income <= limit:
                rate_base = min(rate_base, limit)
    threshold, _previous = band_threshold_crossed(rate_base, regime, policy)
    surcharge = compute_surcharge(
        policy=policy, special_at_threshold=capital_gains_tax, rate_base=rate_base,
        total_income=total_income,
        tax_on_normal_income=tax_after_rebate,
        tax_on_special_rate_income=capital_gains_tax,
        regime=regime,
        tax_at_threshold=tax_at(threshold) if threshold > 0 else None,
    )

    base = sum(Decimal(str(round(x, 8))) for x in
               (tax_after_rebate, capital_gains_tax, surcharge["surcharge"]))
    cess = base * Decimal(str(policy.cess))
    liability = base + cess
    payments = sum(Decimal(str(x)) for x in (tds_paid, advance_tax, tcs, self_assessment))
    total_tax_liability = float(liability)

    # n11 compares the two regimes without knowing which produced them, and the
    # results page renders whichever the taxpayer picked, so both must carry the
    # same keys. Anything a regime does not allow is reported as zero rather
    # than omitted -- a missing key reads as a bug at the call site, while a
    # zero correctly says "this regime grants none of it".
    result = {
        **policy.metadata(),
        "resident": resident, "age_bracket": age_bracket,
        "regime": regime, "rebate": regular, "rebate_relief": rebate_relief,
        "surcharge_relief": surcharge["marginal_relief"],
        "capital_gains_breakdown": cg,
        "total_gross_income": gross_total_income + special_income,
        "slab_gains": slab_taxed_gains(capital_gains),
        "total_paid": float(payments),
        "advance_only": advance_tax, "self_assessment_tax": self_assessment, "tcs": tcs,
        "hra_exemption": 0.0, "lta_exemption": 0.0,
        "standard_deduction": 0.0,
        "professional_tax": 0.0,
        "employer_nps": 0.0,
        "chapter_via": {},
        "gross_total_income": gross_total_income,
        "special_rate_income": special_income,
        "total_income_including_gains": total_income,
        "total_deductions": total_deductions,
        "taxable_income": taxable_income,
        "slab_breakdown": bands,
        "tax_on_income": tax_on_income,
        "rebate_87a": rebate_87a,
        "tax_after_rebate": tax_after_rebate,
        "capital_gains_tax": capital_gains_tax,
        "capital_gains_dates_assumed": cg["dates_assumed"],
        "section_112a_exemption_used": cg["section_112a_exemption_used"],
        "indexation_option_used": cg["indexation_option_used"],
        "surcharge_rate": surcharge["surcharge_rate"],
        "surcharge_before_relief": surcharge["surcharge_before_relief"],
        "marginal_relief": surcharge["marginal_relief"],
        "surcharge": surcharge["surcharge"],
        "cess": float(cess),
        "total_tax_liability": total_tax_liability,
        "tds_already_paid": tds_paid,
        "advance_tax_paid": advance_tax + self_assessment,
        "net_payable_or_refund": round_to_ten(liability - payments),
    }
    if extra:
        result.update(extra)
    return result


def compute_old_regime(
    gross_salary: float,
    basic_salary: float,
    hra_received: float,
    rent_paid_monthly: float,
    rent_city_type: str,
    professional_tax: float,
    deductions: dict,
    tds_paid: float,
    advance_tax: float = 0.0,
    other_income: float = 0.0,
    capital_gains: dict | None = None,
    age_bracket: str | None = None,
    employer_nps_contribution: float = 0.0,
    government_employee: bool = False,
    *,
    policy: Policy = LEGACY,
    resident: bool = True,
    qualifying_da: float = 0.,
    tcs: float = 0.,
    self_assessment: float = 0.,
) -> dict:
    _check(gross_salary, basic_salary, professional_tax, other_income, tds_paid, advance_tax,
           employer_nps_contribution, qualifying_da, tcs, self_assessment)
    pension_salary = basic_salary + qualifying_da
    if pension_salary > gross_salary or (employer_nps_contribution and not pension_salary):
        raise ValueError("Pension salary must be verified and cannot exceed gross salary.")
    _check(hra_received, rent_paid_monthly)
    if (deductions or {}).get("employee_nps") and gross_salary and not pension_salary:
        raise ValueError("Employee pension requires a qualifying salary amount.")
    _check(*(v for v in (deductions or {}).values() if type(v) in (int, float)))
    rent_paid_annual = (rent_paid_monthly or 0.0) * 12
    hra_exemption = calculate_hra_exemption(
        pension_salary, hra_received, rent_paid_annual, rent_city_type
    )

    lta = (deductions or {}).get("eligible_lta", 0.)
    if lta + hra_exemption > gross_salary:
        raise ValueError("Exempt allowances exceed gross salary.")
    salary_after_exemptions = gross_salary - hra_exemption - lta
    standard_deduction = standard_deduction_allowed(
        salary_after_exemptions, policy.limits.standard_old
    )
    # Article 276(2) caps what a state may levy, so a larger figure is a
    # misread payslip rather than a deductible amount.
    prof_tax = min(max(0.0, professional_tax or 0.0), policy.limits.professional)

    salary_income = max(0.0, salary_after_exemptions - standard_deduction - prof_tax)
    gross_total_income = salary_income + max(0.0, other_income or 0.0)

    deductions = dict(deductions or {})
    if age_bracket or not resident:
        deductions["self_senior_citizen"] = resident and age_bracket in ("senior", "super_senior")
    deductions.update(pension_salary=pension_salary, employed=gross_salary > 0,
                      gross_income=gross_total_income + slab_taxed_gains(capital_gains or {}))
    deductions["employer_nps_deductible"] = compute_80ccd_2(
        employer_nps_contribution, pension_salary, "old", government_employee, policy
    )
    chapter_via = compute_chapter_via_deductions(deductions, policy)
    # Compute the qualifying limit after other deductions, excluding special-rate gains.
    ordinary_income = gross_total_income + slab_taxed_gains(capital_gains or {})
    adjusted_income = ordinary_income - chapter_via["total"]
    donation = donation_deduction(deductions.get("donation_review"), adjusted_income)
    chapter_via["donations_80g"] = donation
    chapter_via["total"] += donation
    # Chapter VI-A can reduce income to nil but never below it.
    total_deductions = min(chapter_via["total"], ordinary_income)

    return _finalise(
        policy=policy, resident=resident, tcs=tcs, self_assessment=self_assessment,
        regime="old",
        age_bracket=age_bracket,
        gross_total_income=gross_total_income,
        total_deductions=total_deductions,
        capital_gains=capital_gains or {},
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        extra={
            "gross_salary": gross_salary,
            "hra_exemption": hra_exemption, "lta_exemption": lta,
            "employer_nps": chapter_via["employer_nps"],
            "standard_deduction": standard_deduction,
            "salary_income": salary_income,
            "professional_tax": prof_tax,
            "chapter_via": chapter_via,
        },
    )


def compute_new_regime(
    gross_salary: float,
    professional_tax: float,
    tds_paid: float,
    advance_tax: float = 0.0,
    other_income: float = 0.0,
    capital_gains: dict | None = None,
    age_bracket: str | None = None,
    employer_nps_contribution: float = 0.0,
    basic_salary: float = 0.0,
    *,
    policy: Policy = LEGACY,
    resident: bool = True,
    qualifying_da: float = 0.,
    tcs: float = 0.,
    self_assessment: float = 0.,
) -> dict:
    _check(gross_salary, basic_salary, professional_tax, other_income, tds_paid, advance_tax,
           employer_nps_contribution, qualifying_da, tcs, self_assessment)
    pension_salary = basic_salary + qualifying_da
    if pension_salary > gross_salary or (employer_nps_contribution and not pension_salary):
        raise ValueError("Pension salary must be verified and cannot exceed gross salary.")
    standard_deduction = standard_deduction_allowed(gross_salary, policy.limits.standard_new)
    employer_nps = compute_80ccd_2(employer_nps_contribution, pension_salary, "new", policy=policy)

    salary_income = max(0.0, (gross_salary or 0.0) - standard_deduction)
    gross_total_income = salary_income + max(0.0, other_income or 0.0)
    total_deductions = min(employer_nps, gross_total_income + slab_taxed_gains(capital_gains or {}))

    return _finalise(
        policy=policy, resident=resident, tcs=tcs, self_assessment=self_assessment,
        regime="new",
        age_bracket=age_bracket,
        gross_total_income=gross_total_income,
        total_deductions=total_deductions,
        capital_gains=capital_gains or {},
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        extra={
            "gross_salary": gross_salary,
            "standard_deduction": standard_deduction,
            "salary_income": salary_income,
            "employer_nps": total_deductions,
        },
    )
