from tax.policies import for_state
from graph.nodes._income import (
    derive_advance_tax,
    derive_gross_salary,
    derive_other_income,
    derive_tds,
)
from graph.state import ITRState
from tax.capital_gains import normalise_capital_gains
from tax.money import optional_amount
from tax.regimes import compute_new_regime, compute_old_regime


def _to_number(value) -> float:
    return optional_amount(value) or 0.0


def compute_comparison(state: ITRState, business_income: float | None = None) -> tuple[dict, dict]:
    """Build both regimes from the same reconciled income and credit sources."""
    form16 = state.get("form16_partb") or {}
    profile = state.get("deduction_profile") or {}

    gross_salary, gross_source = derive_gross_salary(state, allow_bank_estimate=business_income is None)
    basic_salary = _to_number(form16.get("basic_salary"))
    hra_received = _to_number(form16.get("hra_received"))
    professional_tax = _to_number(form16.get("professional_tax"))

    # Form 26AS stays authoritative whenever it is present. When it is absent
    # the Form 16 figure is used instead, because telling a taxpayer whose
    # employer already deducted tax that they owe it again is a worse error
    # than claiming a figure that could not be cross-checked.
    tds_paid, tds_source, tds_cross_verified = derive_tds(state)
    salary_tds = tds_paid
    other_tds = _to_number((state.get("form26as") or {}).get("total_tds_non_salary"))
    tds_paid += other_tds
    statement = state.get("form26as") or {}
    self_paid = _to_number(statement.get("self_assessment_tax_paid"))
    advance_tax = round(derive_advance_tax(state) - self_paid, 2)
    policy = for_state(state)
    gross_source = policy.document_label(gross_source)
    tds_source = policy.document_label(tds_source)
    resident = state.get("resident", True)
    tcs = _to_number(statement.get("total_tcs"))
    da = _to_number(form16.get("qualifying_da"))

    deductions = {
        "employee_nps": 0. if profile.get("exclude_employee_nps") else _to_number(form16.get("deduction_80ccd1")),
        "annuity": _to_number(form16.get("annuity")),
        "eligible_lta": _to_number(form16.get("lta_exemption")),
        "total_80c": _to_number(profile.get("total_80c")),
        "nps_additional": _to_number(profile.get("nps_additional")),
        "health_insurance_self": _to_number(profile.get("health_insurance_self")),
        "health_insurance_parents": _to_number(profile.get("health_insurance_parents")),
        "self_senior_citizen": bool(profile.get("self_senior_citizen")),
        "parents_senior_citizen": bool(profile.get("parents_senior_citizen")),
        "housing_category": profile.get("housing_category"),
        "home_loan_interest": _to_number(profile.get("home_loan_interest")),
        "education_loan_interest": _to_number(profile.get("education_loan_interest")),
        "donation_review": profile.get("donation_review"),
        "savings_interest": _to_number(profile.get("savings_interest")),
        "deposit_interest": _to_number(profile.get("deposit_interest")),
    }

    capital_gains = normalise_capital_gains(state.get("capital_gains") or {})
    age_bracket = state.get("age_group") or profile.get("age_bracket") or (
        "senior" if profile.get("self_senior_citizen") else "below_60"
    )
    employer_nps = _to_number(profile.get("employer_nps_contribution"))
    other_income = derive_other_income(profile)

    old_regime = compute_old_regime(
        policy=policy, resident=resident, tcs=tcs, self_assessment=self_paid, qualifying_da=da,
        gross_salary=gross_salary,
        basic_salary=basic_salary,
        hra_received=hra_received,
        rent_paid_monthly=_to_number(profile.get("rent_paid_monthly")),
        rent_city_type=profile.get("rent_city_type") or "non-metro",
        professional_tax=professional_tax,
        deductions=deductions,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=other_income + (business_income or 0.0),
        capital_gains=capital_gains,
        age_bracket=age_bracket,
        employer_nps_contribution=employer_nps,
        government_employee=state.get("government_employer", bool(profile.get("government_employee"))),
    )
    new_regime = compute_new_regime(
        policy=policy, resident=resident, tcs=tcs, self_assessment=self_paid, qualifying_da=da,
        gross_salary=gross_salary,
        professional_tax=professional_tax,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=other_income + (business_income or 0.0),
        capital_gains=capital_gains,
        age_bracket=age_bracket,
        employer_nps_contribution=employer_nps,
        basic_salary=basic_salary,
    )

    for result in (old_regime, new_regime):
        result.update(gross_salary=gross_salary, salary_source=gross_source,
                      business_income=business_income, other_income=other_income,
                      salary_tds=salary_tds, other_tds=other_tds,
                      tds_source=tds_source, tds_cross_verified=tds_cross_verified)
    return old_regime, new_regime
