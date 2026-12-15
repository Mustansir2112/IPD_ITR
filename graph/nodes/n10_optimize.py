"""Planning scenarios never mutate the taxpayer's selected claims."""
from graph.nodes._computation import compute_comparison
from graph.state import ITRState
from tax.policies import for_state
from tax.rules import retrieve


def optimize_taxes(state: ITRState) -> dict:
    policy = for_state(state)
    profile = state.get("deduction_profile") or {}
    old = state.get("old_regime") or {}
    claims = old.get("chapter_via") or {}
    caps = policy.limits
    senior = state.get("resident", True) and old.get("age_bracket") in ("senior", "super_senior")
    topics = [
        ("investments", "total_80c", "Eligible investments", caps.investments),
        ("additional_nps", "nps_additional", "Additional NPS", caps.additional_nps),
        ("health_insurance", "health_insurance_self", "Self and family insurance",
         caps.senior_health if senior else caps.health),
        ("health_insurance", "health_insurance_parents", "Parents' insurance",
         caps.senior_health if profile.get("parents_senior_citizen") else caps.health),
    ]
    suggestions = []
    sources = retrieve(policy, "rebate salary employer_nps surcharge forms " + " ".join(t[0] for t in topics))
    for topic, field, label, cap in topics:
        claimed = claims.get(field, 0.)
        gap = cap - claimed
        rule = next((row for row in sources if row["topic"] == topic), None)
        if not rule or gap <= 0 or not old.get("total_tax_liability"):
            continue
        alternate = state.copy()
        alternate["deduction_profile"] = {**profile, field: profile.get(field, 0.) + gap}
        simulated, _ = compute_comparison(alternate, old.get("business_income"))
        saving = round(old["total_tax_liability"] - simulated["total_tax_liability"], 2)
        if saving <= 0:
            continue
        section = rule["section"] + (" (parents)" if field.endswith("parents") else "")
        suggestions.append(dict(section=section, label=label, current_claimed=claimed,
                                maximum_allowed=cap, gap=gap, additional_tax_saved=saving,
                                source_url=rule["source_url"], suggested_instruments=[],
                                description=f"{label} under the old regime. This independent estimate assumes "
                                "the full unused amount qualifies. Do not add estimates together."))
    audit = [*state.get("audit_trail", []), f"Planning scenarios checked under {policy.label}"]
    return {"optimization_suggestions": suggestions, "rule_sources": sources,
            "rag_context_used": ", ".join(row["version"] for row in sources) or "No verified guidance available",
            "audit_trail": audit, "current_phase": "optimization_done"}
