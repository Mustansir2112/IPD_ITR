"""An extracted conversation is a proposal until the taxpayer verifies the facts."""
from langgraph.types import interrupt

from graph.state import ITRState
from tax.policies import for_state

LABELS = {
    "total_80c": "Eligible investments including payroll, excluding pension already listed",
    "nps_additional": "Separate additional personal pension payment",
    "employer_nps_contribution": "Employer pension included in gross salary",
    "health_insurance_self": "Eligible non-cash family health premiums",
    "health_insurance_parents": "Eligible non-cash premiums for parents",
    "home_loan_interest": "Interest on a self-occupied home",
    "education_loan_interest": "Qualifying education interest within the eight-year window",
    "rent_paid_monthly": "Monthly rent for the full year",
    "savings_interest": "Savings interest included as income",
    "deposit_interest": "Other deposit interest included as income",
}


def validate_claims(pending: dict, value) -> dict:
    if not isinstance(value, dict) or value.get("action") not in ("confirm", "exclude"):
        raise ValueError("Confirm these entries or exclude the optional claims.")
    if value["action"] == "exclude":
        return {"action": "exclude"}
    if pending.get("housing") and value.get("housing_category") not in ("qualified", "other"):
        raise ValueError("Confirm the qualifying home loan conditions.")
    return {"action": "confirm", "housing_category": value.get("housing_category") if pending.get("housing") else None}


def review_claims(state: ITRState) -> dict:
    if state.get("demo_mode"):
        return {}
    profile = dict(state.get("deduction_profile") or {})
    form = state.get("form16_partb") or {}
    policy = for_state(state)
    rows = [{"label": label, "amount": profile[key]} for key, label in LABELS.items()
            if profile.get(key) and (key != "total_80c" or profile[key] != profile.get("employer_80c"))]
    if profile.get("rent_paid_monthly"):
        rows.append({"label": "Rent city", "amount": profile.get("rent_city") or "Unknown"})
    if profile.get("health_insurance_parents"):
        rows.append({"label": "Resident senior parent covered",
                     "amount": "Yes" if profile.get("parents_senior_citizen") else "No"})
    if form.get("deduction_80ccd1"):
        rows.append({"label": "Employee pension separate from additional pension", "amount": form["deduction_80ccd1"]})
    if not rows:
        return {}
    pending = {"type": "claim_review", "items": rows, "policy": policy.label,
               "housing": bool(profile.get("home_loan_interest"))}
    decision = validate_claims(pending, interrupt(pending))
    if decision["action"] == "exclude":
        for key in LABELS:
            if key not in ("savings_interest", "deposit_interest"):
                profile[key] = 0.
        profile["total_80c"] = profile.get("employer_80c", 0.)
        profile["exclude_employee_nps"] = True
    else:
        profile["housing_category"] = decision.get("housing_category")
    return {"deduction_profile": profile,
            "audit_trail": [*state["audit_trail"], "Claim review " + decision["action"]]}
