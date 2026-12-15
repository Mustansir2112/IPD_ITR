from tax.policies import for_state
from graph.nodes._computation import compute_comparison
from graph.state import ITRState
from tax.forms import candidate_form


def compute_business_tax(state: ITRState) -> dict:
    """Use the selected method, including salary and personal deductions once."""
    opted_in = state.get("presumptive_opt_in") is True and state.get("presumptive_eligible") is True
    profit = state.get("presumptive_income") if opted_in else state.get("net_profit")
    policy = for_state(state)
    if opted_in and policy.declared_profit_floor:
        profit = max(profit or 0., state.get("net_profit") or 0.)
    flags = list(state.get("validation_flags") or [])
    if profit is None:
        flags.append({"field": "business_income", "severity": "error",
                      "issue": "Actual net profit is missing. Supply a profit and loss statement."})
    elif profit < 0:
        flags.append({"field": "business_income", "severity": "info" if policy.split_gains else "error",
                      "issue": "Business loss recorded. Loss carry-forward requires a separate schedule."})

    old, new = compute_comparison(state, business_income=max(0.0, profit or 0.0))
    total = max(old["total_income_including_gains"], new["total_income_including_gains"])
    form = candidate_form(total, state.get("capital_gains"), business=True, presumptive=opted_in)
    return {
        "old_regime": old, "new_regime": new, "itr_form_type": form,
        "validation_flags": flags,
        "audit_trail": [*(state.get("audit_trail") or []),
                        "nb04_compute_business: compared both regimes after reconciliation"],
        "current_phase": "computation_done",
    }
