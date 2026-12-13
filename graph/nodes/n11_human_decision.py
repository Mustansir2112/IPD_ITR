from langgraph.types import interrupt

from agents.models import groq_fast, invoke_with_retry, response_text
from graph.state import ITRState

SUMMARY_KEYS = (
    "gross_total_income",
    "total_deductions",
    "taxable_income",
    "tax_on_income",
    "rebate_87a",
    "cess",
    "total_tax_liability",
    "tds_already_paid",
    "net_payable_or_refund",
)

REASON_PROMPT = """Write ONE sentence, under 45 words, telling an Indian taxpayer why the \
{recommended} regime is better for them for FY 2025-26.

The figures below are already correct. Quote them exactly. Never compute a new number \
and never contradict these.

- {recommended} regime total tax: Rs {rec_tax:,.0f}
- {other} regime total tax: Rs {other_tax:,.0f}
- Amount saved by choosing {recommended}: Rs {saving:,.0f}
- Deductions that applied under the old regime: {deductions}

Write plainly, address them as "you", and name the specific deductions that made the \
difference where relevant. Output the sentence only, with no preamble or quotation marks.
"""


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _summary(breakdown: dict) -> dict:
    breakdown = breakdown or {}
    return {k: _num(breakdown.get(k)) for k in SUMMARY_KEYS}


def _deduction_description(state: ITRState) -> str:
    profile = state.get("deduction_profile") or {}
    parts = []
    labels = [
        ("total_80c", "80C"),
        ("nps_additional", "NPS 80CCD(1B)"),
        ("hra_exemption_calculated", "HRA exemption"),
        ("health_insurance_self", "80D self"),
        ("health_insurance_parents", "80D parents"),
        ("home_loan_interest", "home loan interest"),
    ]
    for key, label in labels:
        value = _num(profile.get(key))
        if value > 0:
            parts.append(f"{label} Rs {value:,.0f}")
    return ", ".join(parts) if parts else "no deductions beyond the standard deduction"


def human_decision(state: ITRState) -> dict:
    """Recommends a regime, then asks the user to confirm or override it.

    Note on re-execution: when the graph resumes from the interrupt below,
    LangGraph re-runs this whole function and interrupt() returns the stored
    answer instead of pausing. The reason-generation call therefore happens
    twice per session. It is groq_fast and sub-second, so the simplicity of
    keeping the payload complete is worth more than saving one cheap call.
    """
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    old_regime = state.get("old_regime") or {}
    new_regime = state.get("new_regime") or {}

    old_tax = _num(old_regime.get("total_tax_liability"))
    new_tax = _num(new_regime.get("total_tax_liability"))

    recommended = "old" if old_tax <= new_tax else "new"
    other = "new" if recommended == "old" else "old"
    rec_tax, other_tax = (old_tax, new_tax) if recommended == "old" else (new_tax, old_tax)
    saving = abs(other_tax - rec_tax)

    try:
        reason = response_text(invoke_with_retry(groq_fast, REASON_PROMPT.format(
            recommended=recommended, other=other, rec_tax=rec_tax,
            other_tax=other_tax, saving=saving,
            deductions=_deduction_description(state),
        ))).strip().strip('"')
    except Exception as e:
        errors.append(f"Could not generate the regime recommendation reason: {e}")
        reason = (
            f"The {recommended} regime results in tax of Rs {rec_tax:,.0f} compared with "
            f"Rs {other_tax:,.0f} under the {other} regime, saving you Rs {saving:,.0f}."
        )

    audit.append(
        f"n11_human_decision: recommending {recommended} regime "
        f"(old {old_tax:,.0f} vs new {new_tax:,.0f}, saving {saving:,.0f})"
    )

    decision = interrupt({
        "type": "regime_selection",
        "recommended_regime": recommended,
        "recommendation_reason": reason,
        "estimated_saving": saving,
        "old_regime_summary": _summary(old_regime),
        "new_regime_summary": _summary(new_regime),
        "optimization_suggestions": state.get("optimization_suggestions") or [],
    })

    # The user may confirm the recommendation or consciously override it.
    if isinstance(decision, dict):
        chosen = str(decision.get("chosen_regime") or recommended).lower()
        accepted = decision.get("accepted_suggestions") or []
    else:
        chosen = str(decision or recommended).lower()
        accepted = []

    if chosen not in ("old", "new"):
        chosen = recommended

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
        "user_accepted_suggestions": list(accepted),
        "final_tax_breakdown": final_breakdown,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "user_decided",
    }
