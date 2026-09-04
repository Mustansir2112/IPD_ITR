from graph.nodes._income import derive_advance_tax, derive_gross_salary, derive_tds
from graph.state import ITRState
from tax.capital_gains import compute_total_capital_gains_tax
from tax.deductions import CESS_RATE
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


def _apply_capital_gains(breakdown: dict, cg_tax: float) -> dict:
    """Capital gains are taxed at their own special rates in both regimes, so
    they sit outside the slab computation. Cess still applies to them."""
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
    }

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
    )
    new_regime = compute_new_regime(
        gross_salary=gross_salary,
        professional_tax=professional_tax,
        tds_paid=tds_paid,
        advance_tax=advance_tax,
    )

    capital_gains = {
        k: _to_number(v)
        for k, v in (state.get("capital_gains") or {}).items()
        if k not in _SCORER_KEYS
    }
    cg = compute_total_capital_gains_tax(capital_gains)
    cg_tax = cg["total_capital_gains_tax"]

    old_regime = _apply_capital_gains(old_regime, cg_tax)
    new_regime = _apply_capital_gains(new_regime, cg_tax)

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
