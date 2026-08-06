from tax.deductions import (
    STANDARD_DEDUCTION_NEW,
    STANDARD_DEDUCTION_OLD,
    compute_chapter_via_deductions,
)
from tax.hra import calculate_hra_exemption
from tax.slabs import apply_cess, apply_rebate_87a, calculate_new_regime_tax, calculate_old_regime_tax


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
) -> dict:
    rent_paid_annual = (rent_paid_monthly or 0.0) * 12
    hra_exemption = calculate_hra_exemption(basic_salary, hra_received, rent_paid_annual, rent_city_type)

    gross_total_income = max(
        0.0, gross_salary - hra_exemption - STANDARD_DEDUCTION_OLD - (professional_tax or 0.0)
    )

    chapter_via = compute_chapter_via_deductions(deductions)
    total_deductions = chapter_via["total"]

    taxable_income = max(0.0, gross_total_income - total_deductions)

    tax_on_income = calculate_old_regime_tax(taxable_income)
    tax_after_rebate = apply_rebate_87a(tax_on_income, taxable_income, "old")
    rebate_87a = tax_on_income - tax_after_rebate
    cess = apply_cess(tax_after_rebate) - tax_after_rebate
    total_tax_liability = tax_after_rebate + cess

    return {
        "gross_total_income": gross_total_income,
        "total_deductions": total_deductions,
        "taxable_income": taxable_income,
        "tax_on_income": tax_on_income,
        "rebate_87a": rebate_87a,
        "tax_after_rebate": tax_after_rebate,
        "cess": cess,
        "total_tax_liability": total_tax_liability,
        "tds_already_paid": tds_paid,
        "advance_tax_paid": advance_tax,
        "net_payable_or_refund": total_tax_liability - tds_paid - advance_tax,
    }


def compute_new_regime(
    gross_salary: float,
    professional_tax: float,
    tds_paid: float,
    advance_tax: float = 0.0,
) -> dict:
    # New regime (Section 115BAC) allows only the standard deduction from
    # salary income -- professional tax (Sec 16(iii)) is not deductible here.
    # The new regime's standard deduction is 75,000, not the old regime's
    # 50,000: Finance (No. 2) Act 2024 raised it for this regime only.
    gross_total_income = max(0.0, gross_salary - STANDARD_DEDUCTION_NEW)
    total_deductions = float(STANDARD_DEDUCTION_NEW)

    taxable_income = gross_total_income

    tax_on_income = calculate_new_regime_tax(taxable_income)
    tax_after_rebate = apply_rebate_87a(tax_on_income, taxable_income, "new")
    rebate_87a = tax_on_income - tax_after_rebate
    cess = apply_cess(tax_after_rebate) - tax_after_rebate
    total_tax_liability = tax_after_rebate + cess

    return {
        "gross_total_income": gross_total_income,
        "total_deductions": total_deductions,
        "taxable_income": taxable_income,
        "tax_on_income": tax_on_income,
        "rebate_87a": rebate_87a,
        "tax_after_rebate": tax_after_rebate,
        "cess": cess,
        "total_tax_liability": total_tax_liability,
        "tds_already_paid": tds_paid,
        "advance_tax_paid": advance_tax,
        "net_payable_or_refund": total_tax_liability - tds_paid - advance_tax,
    }
