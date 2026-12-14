from langgraph.types import interrupt

from graph.state import ITRState
from tax.business import (
    check_44ad_eligibility,
    check_44ada_eligibility,
    compute_presumptive_income_44ad,
    compute_presumptive_income_44ada,
)


def check_presumptive(state: ITRState) -> dict:
    """Offer an evidenced scheme and record eligibility separately from consent."""
    receipts = state.get("gross_receipts")
    cash = state.get("cash_receipts")
    digital = state.get("digital_receipts")
    activity = state.get("business_type") or "other"
    scheme = None
    amount = None
    if receipts is not None and receipts > 0 and activity != "other":
        split_known = (cash is not None and digital is not None and min(cash, digital) >= 0
                       and abs(receipts - cash - digital) < 0.01)
        if check_44ada_eligibility(receipts, activity, cash if split_known else None)["eligible"]:
            scheme = "44ADA"
            amount = compute_presumptive_income_44ada(receipts)
        elif split_known and check_44ad_eligibility(receipts, activity, cash)["eligible"]:
            scheme = "44AD"
            amount = compute_presumptive_income_44ad(digital, cash)

    opt_in = None
    if scheme:
        answer = interrupt({
            "type": "presumptive_opt_in", "scheme": scheme, "gross_receipts": receipts,
            "presumptive_income": amount, "actual_net_profit": state.get("net_profit"),
            "message": "Choose a computation method. Confirm that the scheme applies "
                       "to your activity and election history before opting in.",
        })
        if not isinstance(answer, dict) or type(answer.get("opt_in")) is not bool:
            raise ValueError("Select a business computation method.")
        opt_in = answer["opt_in"]

    return {
        "presumptive_eligible": scheme is not None,
        "presumptive_scheme": scheme,
        "presumptive_opt_in": opt_in,
        "presumptive_opt_in_confirmed": opt_in is not None,
        "presumptive_income": amount if opt_in else None,
        "audit_trail": [*(state.get("audit_trail") or []),
                        f"nb03_check_presumptive: method selected: {scheme if opt_in else 'actual'}"],
        "current_phase": "form_selected",
    }
