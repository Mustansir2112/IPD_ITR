"""Deriving gross salary and TDS from whichever documents the taxpayer has.

Real filings frequently arrive with only part of the paperwork. A Form 16 Part
A alone carries no salary breakup, but it does state the amount paid and the
tax deducted -- reading only Part B leaves such a taxpayer with an income of
zero and no tax credit, which is badly wrong in both directions at once.
Centralised here so n05, n09 and nb04 cannot drift apart on it.
"""

from graph.state import ITRState


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return 0.0
    return 0.0


def _annualise_certificate(certificate: dict) -> tuple[float, str]:
    """A salary certificate almost always states a MONTHLY figure. Reading it
    as an annual one under-declares the salary twelvefold, so the multiplier is
    applied here rather than left to whichever caller happens to notice.

    An explicitly annual figure on the certificate wins, and a stated
    months_covered (a mid-year joiner gets a certificate for part of the year)
    overrides the assumed twelve.
    """
    annual = _num(certificate.get("gross_annual_income"))
    if annual > 0:
        return annual, "employer's salary certificate (annual figure)"

    monthly = _num(certificate.get("gross_monthly_income"))
    if monthly <= 0:
        return 0.0, "no document"

    months = _num(certificate.get("months_covered"))
    if not 0 < months <= 12:
        months = 12.0

    return (
        monthly * months,
        f"employer's salary certificate ({monthly:,.0f}/month x {months:.0f} months)",
    )


def derive_gross_salary(
    state: ITRState, allow_bank_estimate: bool = True
) -> tuple[float, str]:
    """Returns (gross salary, which document it came from).

    Preference order:
      1. Form 16 Part B gross_salary  -- the actual Section 17(1) figure
      2. Form 16 Part A total_amount_paid -- amount paid/credited by the
         employer, which is the salary for TDS purposes
      3. Employer's salary certificate, annualised from its monthly figure
      4. Bank statement estimate, only when allow_bank_estimate is True

    The bank estimate is inferred from recurring credits, so on the business
    track it is the business turnover rather than a salary. Callers computing
    business income must pass allow_bank_estimate=False or the same money is
    counted once as turnover and again as salary.
    """
    partb = state.get("form16_partb") or {}
    parta = state.get("form16_parta") or {}
    certificate = state.get("salary_certificate") or {}
    bank = state.get("bank_analysis") or {}

    gross = _num(partb.get("gross_salary"))
    if gross > 0:
        return gross, "Form 16 Part B"

    gross = _num(parta.get("total_amount_paid"))
    if gross > 0:
        return gross, "Form 16 Part A (amount paid or credited)"

    gross, source = _annualise_certificate(certificate)
    if gross > 0:
        return gross, source

    if allow_bank_estimate:
        gross = _num(bank.get("estimated_annual_gross"))
        if gross > 0:
            return gross, "bank statement estimate"

    return 0.0, "no document"


def derive_tds(state: ITRState) -> tuple[float, str, bool]:
    """Returns (TDS, source, cross_verified).

    Form 26AS is the department's own record and stays authoritative whenever
    it is present -- a taxpayer can only claim credit for tax actually
    deposited against their PAN. But when no 26AS was uploaded at all, falling
    back to the Form 16 figure is far better than claiming nothing: a taxpayer
    whose employer already deducted tax would otherwise be told to pay it a
    second time. cross_verified is False in that case so the caller can warn.
    """
    form26as = state.get("form26as") or {}
    parta = state.get("form16_parta") or {}
    partb = state.get("form16_partb") or {}

    # Must test for a usable figure, not for a non-empty dict. n03 annotates
    # every extraction with confidence bookkeeping, so a Form 26AS whose TDS
    # field failed to extract is still a truthy dict -- treating that as
    # authoritative returned zero credit AND suppressed the warning that would
    # have told the taxpayer why.
    from_26as = _num(form26as.get("total_tds_salary"))
    if from_26as > 0:
        return from_26as, "Form 26AS", True

    from_form16 = max(
        _num(parta.get("tds_total")),
        _num(partb.get("tds_as_per_form16")),
    )
    if from_form16 > 0:
        source = (
            "Form 16 (Form 26AS showed no salary TDS)"
            if form26as
            else "Form 16 (no Form 26AS uploaded)"
        )
        return from_form16, source, False

    return 0.0, "no document", False


def derive_advance_tax(state: ITRState) -> float:
    form26as = state.get("form26as") or {}
    return _num(form26as.get("advance_tax_paid")) + _num(
        form26as.get("self_assessment_tax_paid")
    )


def derive_other_income(profile: dict | None) -> float:
    """Income under 'other sources' that the discovery conversation collected.

    Bank and deposit interest were being claimed as an 80TTA/80TTB DEDUCTION
    while never being added to income in the first place, so a taxpayer with
    72,000 of interest had 50,000 subtracted from a total that never included
    the 72,000. The deduction only makes sense against income that is there,
    and the generated ITR JSON already reported the interest as income, so the
    computation and the return contradicted each other.
    """
    profile = profile or {}
    return (
        _num(profile.get("other_income"))
        + _num(profile.get("savings_interest"))
        + _num(profile.get("deposit_interest"))
    )
