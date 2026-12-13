from graph.nodes._income import (
    derive_advance_tax,
    derive_gross_salary,
    derive_other_income,
    derive_tds,
)
from graph.state import ITRState
from tax.capital_gains import normalise_capital_gains
from tax.regimes import compute_new_regime, compute_old_regime

_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}


def _to_number(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return 0.0
    return 0.0


def compute_taxes(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    flags = list(state.get("validation_flags") or [])

    form16 = state.get("form16_partb") or {}
    profile = state.get("deduction_profile") or {}

    gross_salary, gross_source = derive_gross_salary(state)
    basic_salary = _to_number(form16.get("basic_salary"))
    hra_received = _to_number(form16.get("hra_received"))
    professional_tax = _to_number(form16.get("professional_tax"))

    # Form 26AS stays authoritative whenever it is present. When it is absent
    # the Form 16 figure is used instead, because telling a taxpayer whose
    # employer already deducted tax that they owe it again is a worse error
    # than claiming a figure that could not be cross-checked.
    tds_paid, tds_source, tds_cross_verified = derive_tds(state)
    advance_tax = derive_advance_tax(state)

    deductions = {
        "total_80c": _to_number(profile.get("total_80c")),
        "nps_additional": _to_number(profile.get("nps_additional")),
        "health_insurance_self": _to_number(profile.get("health_insurance_self")),
        "health_insurance_parents": _to_number(profile.get("health_insurance_parents")),
        "self_senior_citizen": bool(profile.get("self_senior_citizen")),
        "parents_senior_citizen": bool(profile.get("parents_senior_citizen")),
        "home_loan_interest": _to_number(profile.get("home_loan_interest")),
        "donations_80g": _to_number(profile.get("donations_80g")),
        "savings_interest": _to_number(profile.get("savings_interest")),
        "deposit_interest": _to_number(profile.get("deposit_interest")),
    }

    capital_gains = normalise_capital_gains(state.get("capital_gains") or {})
    age_bracket = profile.get("age_bracket") or (
        "senior" if profile.get("self_senior_citizen") else "below_60"
    )
    employer_nps = _to_number(profile.get("employer_nps_contribution"))
    other_income = derive_other_income(profile)

    old_regime = compute_old_regime(
        gross_salary=gross_salary,
        basic_salary=basic_salary,
        hra_received=hra_received,
        rent_paid_monthly=_to_number(profile.get("rent_paid_monthly")),
        rent_city_type=profile.get("rent_city_type") or "non-metro",
        professional_tax=professional_tax,
        deductions=deductions,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=other_income,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
        employer_nps_contribution=employer_nps,
        government_employee=bool(profile.get("government_employee")),
    )
    new_regime = compute_new_regime(
        gross_salary=gross_salary,
        professional_tax=professional_tax,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
        other_income=other_income,
        capital_gains=capital_gains,
        age_bracket=age_bracket,
        employer_nps_contribution=employer_nps,
    )

    cg_tax = old_regime["capital_gains_tax"]

    audit.append(
        "n09_compute_taxes: gross {:,.0f} from {}, TDS {:,.0f} from {}".format(
            gross_salary, gross_source, tds_paid, tds_source
        )
    )

    if gross_salary <= 0:
        flags.append({
            "field": "gross_salary",
            "issue": "No salary figure could be read from the documents provided, so "
                     "the return shows no income. Upload Form 16 Part B, which "
                     "contains the salary breakup.",
            "severity": "error",
        })
    elif not (state.get("form16_partb") or {}).get("gross_salary"):
        flags.append({
            "field": "gross_salary",
            "issue": f"Salary of {gross_salary:,.0f} was taken from {gross_source} "
                     f"because Form 16 Part B was not provided. Allowances and "
                     f"exemptions such as HRA cannot be claimed without it.",
            "severity": "warning",
        })

    if tds_paid > 0 and not tds_cross_verified:
        flags.append({
            "field": "tds_credit",
            "issue": f"TDS of {tds_paid:,.0f} was taken from Form 16 and could not be "
                     f"cross-checked against Form 26AS. Upload Form 26AS to confirm "
                     f"the credit the department actually holds.",
            "severity": "warning",
        })

    if cg_tax > 0:
        audit.append(f"n09_compute_taxes: capital gains tax {cg_tax:,.0f} added to both regimes")
    if old_regime.get("capital_gains_dates_assumed"):
        flags.append({
            "field": "capital_gains",
            "issue": "Your capital gains statement did not separate transactions "
                     "before and after 23 July 2024, when the rates changed. The "
                     "higher post-July rates were applied to all of them, so the "
                     "tax may be overstated if you sold earlier in the year. "
                     "Upload a statement that splits the year at that date.",
            "severity": "warning",
        })
    if old_regime.get("indexation_option_used"):
        audit.append(
            "n09_compute_taxes: property gain taxed at 20% with indexation rather "
            "than 12.5% without, being the lower of the two"
        )
    for label, regime in (("OLD", old_regime), ("NEW", new_regime)):
        if regime["surcharge_rate"] > 0:
            audit.append(
                "n09_compute_taxes: {} surcharge at {:.0%} = {:,.0f}{}".format(
                    label, regime["surcharge_rate"], regime["surcharge"],
                    " after marginal relief of {:,.0f}".format(regime["marginal_relief"])
                    if regime["marginal_relief"] > 0 else "",
                )
            )
    audit.append(
        "n09_compute_taxes: OLD taxable {:,.0f} liability {:,.0f} | "
        "NEW taxable {:,.0f} liability {:,.0f}".format(
            old_regime["taxable_income"], old_regime["total_tax_liability"],
            new_regime["taxable_income"], new_regime["total_tax_liability"],
        )
    )

    return {
        "old_regime": old_regime,
        "new_regime": new_regime,
        "validation_flags": flags,
        "audit_trail": audit,
        "current_phase": "computation_done",
    }
