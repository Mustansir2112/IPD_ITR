from tax.policies import for_state
from langgraph.types import interrupt

from graph.state import ITRState
from tax.forms import candidate_form

SUMMARY_KEYS = (
    "gross_salary",
    "standard_deduction",
    "professional_tax",
    "hra_exemption",
    "salary_income",
    "gross_total_income",
    "total_deductions",
    "taxable_income",
    "total_income_including_gains",
    "tax_on_income",
    "rebate_87a", "rebate", "rebate_relief", "surcharge_relief", "capital_gains_tax",
    "surcharge", "total_paid", "lta_exemption", "total_gross_income",
    "cess",
    "total_tax_liability",
    "tds_already_paid",
    "net_payable_or_refund",
)

def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _summary(breakdown: dict) -> dict:
    breakdown = breakdown or {}
    return {k: _num(breakdown.get(k)) for k in SUMMARY_KEYS}


def human_decision(state: ITRState) -> dict:
    """Compare deterministic liabilities and interrupt for an explicit choice."""
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    old_regime = state.get("old_regime") or {}
    new_regime = state.get("new_regime") or {}

    old_tax = _num(old_regime.get("total_tax_liability"))
    new_tax = _num(new_regime.get("total_tax_liability"))

    recommended = "old" if old_tax < new_tax else "new"
    saving = abs(old_tax - new_tax)

    reason = (
        f"Old-regime liability is Rs {old_tax:,.0f}. New-regime liability is Rs {new_tax:,.0f}. "
        f"The difference is Rs {saving:,.0f}."
    )
    policy = for_state(state)
    reason += (f" The {recommended} regime has the lower liability after deductions, rebate and cess."
               if saving else " Liabilities tie. The default new regime is shown.")
    review = (state.get("deduction_profile") or {}).get("donation_review")
    if review:
        allowed = old_regime["chapter_via"]["donations_80g"]
        reason += (f" Section {policy.sections['donations']} deduction under the old regime is Rs {allowed:,.2f}."
                   " The new regime excludes this deduction.")

    audit.append(
        f"n11_human_decision: recommending {recommended} regime "
        f"(old {old_tax:,.0f} vs new {new_tax:,.0f}, saving {saving:,.0f})"
    )

    decision = interrupt({
        "type": "regime_selection", "policy": policy.metadata(),
        "recommended_regime": recommended,
        "recommendation_reason": reason,
        "estimated_saving": saving,
        "old_regime_summary": _summary(old_regime),
        "new_regime_summary": _summary(new_regime),
        "optimization_suggestions": state.get("optimization_suggestions") or [],
    })

    if not isinstance(decision, dict) or decision.get("chosen_regime") not in ("old", "new"):
        raise ValueError("Choose a tax regime.")
    chosen = decision["chosen_regime"]
    accepted = decision.get("accepted_suggestions") or []

    final_breakdown = old_regime if chosen == "old" else new_regime

    if chosen == recommended:
        audit.append(f"n11_human_decision: user confirmed the {chosen} regime")
    else:
        audit.append(
            f"n11_human_decision: user OVERRODE the recommendation and chose the "
            f"{chosen} regime (costing an extra Rs {saving:,.0f})"
        )

    return {
        "recommended_regime": recommended,
        "recommendation_reason": reason,
        "user_chosen_regime": chosen,
        "itr_form_type": candidate_form(
            final_breakdown["total_income_including_gains"], state.get("capital_gains"),
            business=state.get("taxpayer_type") in ("business", "mixed", "professional"),
            presumptive=state.get("presumptive_opt_in") is True,
        ),
        "user_accepted_suggestions": list(accepted),
        "final_tax_breakdown": final_breakdown,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "user_decided",
    }
