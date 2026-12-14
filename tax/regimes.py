"""Full regime computations. FY 2024-25 / AY 2025-26.

The order below is the order the Act prescribes, and it matters:

    salary less exempt allowances and section 16 deductions
    plus other heads of income
    = gross total income
    less Chapter VI-A                       -> total income
    slab tax on total income excluding special-rate capital gains
    plus tax on those gains at their own rates
    less section 87A rebate                 (slab tax only)
    plus surcharge                          (15% ceiling on the gains portion)
    less marginal relief
    plus 4% cess                            (last, on everything)

Capital gains used to be bolted on in the node AFTER the regime had finished,
which put them outside the surcharge base entirely and let the 87A rebate be
granted on the strength of the slab income alone.
"""

from tax.capital_gains import compute_total_capital_gains_tax, slab_taxed_gains
from tax.deductions import (
    MAX_PROFESSIONAL_TAX,
    STANDARD_DEDUCTION_NEW,
    STANDARD_DEDUCTION_OLD,
    compute_80ccd_2,
    compute_chapter_via_deductions,
    standard_deduction_allowed,
)
from tax.money import round_to_ten
from tax.donations import donation_deduction
from tax.hra import calculate_hra_exemption
from tax.slabs import (
    CESS_RATE,
    NEW_SLABS,
    apply_rebate_87a,
    calculate_new_regime_tax,
    calculate_old_regime_tax,
    old_slabs_for_age,
)
from tax.surcharge import band_threshold_crossed, compute_surcharge


def _basic_exemption(regime: str, age_bracket: str | None) -> float:
    """Read off the slab tables rather than restated as a literal.

    This was hardcoded to 3,00,000, so when Finance Act 2025 moved the new
    regime's exemption to 4,00,000 the slab table changed and this did not --
    silently narrowing the shortfall a resident may set against capital gains.
    Deriving it from the first nil band means the two cannot disagree again.
    """
    table = NEW_SLABS if regime == "new" else old_slabs_for_age(age_bracket)
    return float(table[0][0])


def _finalise(
    *,
    regime: str,
    age_bracket: str | None,
    gross_total_income: float,
    total_deductions: float,
    slab_tax_fn,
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
    unused_exemption = max(
        0.0, _basic_exemption(regime, age_bracket) - max(0.0, taxable_income)
    )
    cg = compute_total_capital_gains_tax(
        capital_gains or {}, basic_exemption_available=unused_exemption
    )
    capital_gains_tax = cg["total_capital_gains_tax"]
    special_income = cg["total_gains"]


    # Total income for rate and rebate purposes includes the gains.
    total_income = round_to_ten(taxable_income + special_income)
    taxable_income = max(0.0, total_income - special_income)
    tax_on_income = slab_tax_fn(taxable_income)

    tax_after_rebate = apply_rebate_87a(
        tax_on_income, taxable_income, regime, total_income=total_income
    )
    rebate_87a = tax_on_income - tax_after_rebate

    # Marginal relief needs the tax borne at exactly the threshold crossed.
    # Holding the gains constant and dropping the slab income to the threshold
    # is the standard comparison.
    def tax_at(threshold: float) -> float:
        slab_part = max(0.0, threshold - special_income)
        return slab_tax_fn(slab_part) + capital_gains_tax

    threshold, _previous = band_threshold_crossed(total_income, regime)
    surcharge = compute_surcharge(
        total_income=total_income,
        tax_on_normal_income=tax_after_rebate,
        tax_on_special_rate_income=capital_gains_tax,
        regime=regime,
        tax_at_threshold=tax_at(threshold) if threshold > 0 else None,
    )

    tax_before_cess = tax_after_rebate + capital_gains_tax + surcharge["surcharge"]
    cess = tax_before_cess * CESS_RATE
    total_tax_liability = tax_before_cess + cess

    # n11 compares the two regimes without knowing which produced them, and the
    # results page renders whichever the taxpayer picked, so both must carry the
    # same keys. Anything a regime does not allow is reported as zero rather
    # than omitted -- a missing key reads as a bug at the call site, while a
    # zero correctly says "this regime grants none of it".
    result = {
        "hra_exemption": 0.0,
        "standard_deduction": 0.0,
        "professional_tax": 0.0,
        "employer_nps": 0.0,
        "chapter_via": {},
        "gross_total_income": gross_total_income,
        "special_rate_income": special_income,
        "total_income_including_gains": total_income,
        "total_deductions": total_deductions,
        "taxable_income": taxable_income,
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
        "cess": cess,
        "total_tax_liability": total_tax_liability,
        "tds_already_paid": tds_paid,
        "advance_tax_paid": advance_tax,
        "net_payable_or_refund": round_to_ten(total_tax_liability - tds_paid - advance_tax),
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
) -> dict:
    rent_paid_annual = (rent_paid_monthly or 0.0) * 12
    hra_exemption = calculate_hra_exemption(
        basic_salary, hra_received, rent_paid_annual, rent_city_type
    )

    salary_after_exemptions = max(0.0, (gross_salary or 0.0) - hra_exemption)
    standard_deduction = standard_deduction_allowed(
        salary_after_exemptions, STANDARD_DEDUCTION_OLD
    )
    # Article 276(2) caps what a state may levy, so a larger figure is a
    # misread payslip rather than a deductible amount.
    prof_tax = min(max(0.0, professional_tax or 0.0), MAX_PROFESSIONAL_TAX)

    salary_income = max(0.0, salary_after_exemptions - standard_deduction - prof_tax)
    gross_total_income = salary_income + max(0.0, other_income or 0.0)

    deductions = dict(deductions or {})
    deductions["employer_nps_deductible"] = compute_80ccd_2(
        employer_nps_contribution, basic_salary, "old", government_employee
    )
    chapter_via = compute_chapter_via_deductions(deductions)
    # Compute the qualifying limit after other deductions, excluding special-rate gains.
    ordinary_income = gross_total_income + slab_taxed_gains(capital_gains or {})
    adjusted_income = ordinary_income - chapter_via["total"]
    donation = donation_deduction(deductions.get("donation_review"), adjusted_income)
    chapter_via["donations_80g"] = donation
    chapter_via["total"] += donation
    # Chapter VI-A can reduce income to nil but never below it.
    total_deductions = min(chapter_via["total"], ordinary_income)

    return _finalise(
        regime="old",
        age_bracket=age_bracket,
        gross_total_income=gross_total_income,
        total_deductions=total_deductions,
        slab_tax_fn=lambda income: calculate_old_regime_tax(income, age_bracket),
        capital_gains=capital_gains or {},
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        extra={
            "hra_exemption": hra_exemption,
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
) -> dict:
    """Section 115BAC. No HRA exemption, no Chapter VI-A except 80CCD(2), and
    professional tax under section 16(iii) is not deductible either.

    80CCD(2) is the one that was missing: the employer's NPS contribution is
    deductible here up to 14% of salary for every employee from FY 2024-25,
    government or not. Omitting it over-taxed anyone whose employer contributes.

    professional_tax is accepted so both regimes take the same arguments, and
    deliberately ignored: section 115BAC(2) denies the section 16(iii)
    deduction. Dropping the parameter would make the two call sites diverge and
    invite someone to "fix" the asymmetry by deducting it here.
    """
    del professional_tax
    standard_deduction = standard_deduction_allowed(gross_salary, STANDARD_DEDUCTION_NEW)
    employer_nps = compute_80ccd_2(employer_nps_contribution, basic_salary, "new")

    salary_income = max(0.0, (gross_salary or 0.0) - standard_deduction)
    gross_total_income = salary_income + max(0.0, other_income or 0.0)
    total_deductions = min(employer_nps, gross_total_income)

    return _finalise(
        regime="new",
        age_bracket=age_bracket,
        gross_total_income=gross_total_income,
        total_deductions=total_deductions,
        slab_tax_fn=calculate_new_regime_tax,
        capital_gains=capital_gains or {},
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        extra={
            "standard_deduction": standard_deduction,
            "salary_income": salary_income,
            "employer_nps": employer_nps,
        },
    )
