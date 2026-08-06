from langgraph.types import interrupt

from graph.state import ITRState
from tax.business import (
    check_44ad_eligibility,
    check_44ada_eligibility,
    compute_presumptive_income_44ad,
    compute_presumptive_income_44ada,
)


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def check_presumptive(state: ITRState) -> dict:
    """Decides whether presumptive taxation under 44AD or 44ADA applies.

    Eligibility itself is pure Python from tax/business.py. The node only asks
    the taxpayer when opting in is genuinely their choice -- namely when they
    qualify but declaring actual profit might suit them better.
    """
    audit = list(state.get("audit_trail") or [])

    gross_receipts = _num(state.get("gross_receipts"))
    digital_receipts = _num(state.get("digital_receipts"))
    cash_receipts = _num(state.get("cash_receipts"))
    net_profit = _num(state.get("net_profit"))
    business_type = state.get("business_type") or "other"

    # cash_receipts decides which turnover ceiling applies -- the higher limit
    # under both schemes requires cash to be 5% or less of total receipts.
    ad = check_44ad_eligibility(gross_receipts, business_type, cash_receipts)
    ada = check_44ada_eligibility(gross_receipts, business_type, cash_receipts)

    audit.append(
        f"nb03_check_presumptive: 44AD eligible={ad['eligible']}"
        f"{' (' + str(ad['reason']) + ')' if ad.get('reason') else ''}; "
        f"44ADA eligible={ada['eligible']}"
        f"{' (' + str(ada['reason']) + ')' if ada.get('reason') else ''}"
    )

    if gross_receipts <= 0:
        audit.append("nb03_check_presumptive: no gross receipts known, presumptive not applicable")
        return {
            "presumptive_eligible": False,
            "presumptive_income": None,
            "audit_trail": audit,
            "current_phase": "computation_done",
        }

    if not ad["eligible"] and not ada["eligible"]:
        audit.append("nb03_check_presumptive: not eligible for either scheme, using actual profit")
        return {
            "presumptive_eligible": False,
            "presumptive_income": None,
            "audit_trail": audit,
            "current_phase": "computation_done",
        }

    # 44ADA takes precedence: a specified profession is excluded from 44AD, so
    # when both somehow report eligible the professional scheme is the right one.
    if ada["eligible"]:
        scheme = "44ADA"
        presumptive_income = compute_presumptive_income_44ada(gross_receipts)
    else:
        scheme = "44AD"
        presumptive_income = compute_presumptive_income_44ad(digital_receipts, cash_receipts)

    audit.append(
        f"nb03_check_presumptive: {scheme} presumptive income would be "
        f"{presumptive_income:,.0f} on receipts of {gross_receipts:,.0f}"
    )

    already_confirmed = state.get("presumptive_opt_in_confirmed", False)

    # Bug 7 guard, mirroring n13. Without the flag the node would re-ask the
    # same opt-in question every time the graph routed back through here.
    if not already_confirmed:
        comparison = (
            f"Declaring actual profit would tax you on Rs {net_profit:,.0f}."
            if net_profit > 0 else
            "Your actual profit could not be determined from the documents."
        )
        answer = interrupt({
            "type": "presumptive_opt_in",
            "scheme": scheme,
            "gross_receipts": gross_receipts,
            "presumptive_income": presumptive_income,
            "actual_net_profit": net_profit if net_profit > 0 else None,
            "message": (
                f"Your turnover of Rs {gross_receipts:,.0f} qualifies you for presumptive "
                f"taxation under Section {scheme}. Under this scheme you would be taxed on "
                f"Rs {presumptive_income:,.0f} without needing audited books. {comparison} "
                f"Would you like to opt in?"
            ),
        })

        if isinstance(answer, dict):
            opt_in = bool(answer.get("opt_in", True))
        elif isinstance(answer, bool):
            opt_in = answer
        else:
            opt_in = str(answer).strip().lower() in ("true", "yes", "y", "1", "opt_in")

        audit.append(
            f"nb03_check_presumptive: taxpayer {'opted IN to' if opt_in else 'declined'} "
            f"Section {scheme}"
        )

        return {
            "presumptive_opt_in_confirmed": True,
            "presumptive_eligible": opt_in,
            "presumptive_income": presumptive_income if opt_in else None,
            "audit_trail": audit,
            "current_phase": "computation_done",
        }

    audit.append("nb03_check_presumptive: opt-in already confirmed, not asking again")
    return {
        "presumptive_eligible": state.get("presumptive_eligible", True),
        "presumptive_income": presumptive_income if state.get("presumptive_eligible", True) else None,
        "audit_trail": audit,
        "current_phase": "computation_done",
    }
