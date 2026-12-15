from graph.nodes.review_claims import validate_claims
"""Validate the answer against the question from the current checkpoint."""
from graph.nodes.review_extraction import validate_corrections
from tax.donations import validate_donation


def validate_answer(pending: dict, value):
    kind = pending["type"]
    if kind == "claim_review":
        return validate_claims(pending, value)
    if kind == "donation_review":
        return validate_donation(value)
    if kind == "confidence_confirmation":
        return validate_corrections(pending, value)
    if kind == "deduction_discovery" and isinstance(value, str) and 0 < len(value.strip()) <= 2000:
        if pending.get("demo_amount"):
            from tax.money import optional_amount
            amount = optional_amount(value)
            if amount is None or amount < 0:
                raise ValueError("Enter a non-negative rupee amount.")
        return value.strip()
    if isinstance(value, dict):
        if kind == "presumptive_opt_in" and type(value.get("opt_in")) is bool:
            return {"opt_in": value["opt_in"]}
        if kind == "regime_selection" and value.get("chosen_regime") in ("old", "new"):
            accepted = value.get("accepted_suggestions", [])
            allowed = {s.get("section") for s in pending.get("optimization_suggestions", [])}
            if isinstance(accepted, list) and all(isinstance(s, str) and s in allowed for s in accepted):
                return {"chosen_regime": value["chosen_regime"], "accepted_suggestions": accepted}
    raise ValueError("The answer does not match the current question.")
