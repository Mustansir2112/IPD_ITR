"""Keep discovery's reported amount separate from the taxpayer's confirmed claim."""
from langgraph.types import interrupt

from graph.state import ITRState
from tax.donations import MAX_CASH_DONATION, validate_donation


def review_donation(state: ITRState) -> dict:
    profile = state.get("deduction_profile") or {}
    reported = profile.get("donations_80g")
    if not reported:
        return {}
    answer = interrupt({
        "type": "donation_review",
        "reported_amount": reported,
        "cash_limit": MAX_CASH_DONATION,
    })
    review = validate_donation(answer)
    return {
        "deduction_profile": {**profile, "donation_review": review},
        "audit_trail": [*state["audit_trail"], "Reviewed Section 80G donation"],
    }
