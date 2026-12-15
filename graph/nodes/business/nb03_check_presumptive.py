from tax.policies import for_state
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
    policy = for_state(state)
    receipts = state.get("gross_receipts")
    cash = state.get("cash_receipts")
    digital = state.get("digital_receipts")
    activity = state.get("business_type") or "other"
    scheme = None
    amount = None
    if state.get("resident", True) and receipts is not None and receipts > 0 and activity != "other":
        split_known = (cash is not None and digital is not None and min(cash, digital) >= 0
                       and abs(receipts - cash - digital) < 0.01)
        if check_44ada_eligibility(receipts, activity, cash if split_known else None, policy)["eligible"]:
            scheme = "44ADA"
            amount = compute_presumptive_income_44ada(receipts, policy)
        elif split_known and check_44ad_eligibility(receipts, activity, cash, policy)["eligible"]:
            scheme = "44AD"
            amount = compute_presumptive_income_44ad(digital, cash, policy)

    opt_in = None
    if scheme and amount is not None:
        if policy.declared_profit_floor:
            amount = max(amount, state.get("net_profit") or 0.)
        if policy.assessment is None:
            if scheme == "44AD":
                message = (
                    "Tax Year 2026-27 uses section 58(2), Table row 1. The estimate is 6% of qualifying "
                    "banking/online receipts and 8% of the rest, or actual profit if higher. Before opting in, "
                    "confirm you are a resident individual, HUF, or eligible firm (not an LLP); do not carry on "
                    "a specified profession, commission/brokerage income, or agency business; and are not "
                    "barred by the five-tax-year election rule or claiming a disqualifying Chapter VIII-C "
                    "deduction. The higher ₹3 crore turnover limit requires cash receipts of 5% or less; "
                    "otherwise the limit is ₹2 crore. Verify receipt modes and dates from your records."
                )
            else:
                message = (
                    "Tax Year 2026-27 uses section 58(2), Table row 3. The estimate is 50% of gross receipts "
                    "or actual profit if higher. Before opting in, confirm you are a resident individual or "
                    "eligible firm (not an LLP), and your work is a specified profession. The higher ₹75 lakh "
                    "receipt limit requires cash receipts of 5% or less; otherwise the limit is ₹50 lakh. "
                    "Verify receipt modes and dates from your records."
                )
        else:
            message = (
                "Choose a computation method. Confirm that the scheme applies to your activity and "
                "election history before opting in."
            )
        answer = interrupt({
            "type": "presumptive_opt_in", "scheme": policy.sections["business" if scheme == "44AD" else "profession"], "gross_receipts": receipts,
            "presumptive_income": amount, "actual_net_profit": state.get("net_profit"),
            "message": message,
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
