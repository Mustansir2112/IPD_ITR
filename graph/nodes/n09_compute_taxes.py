from tax.policies import for_state
from graph.nodes._computation import compute_comparison
from graph.state import ITRState


def compute_taxes(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    flags = list(state.get("validation_flags") or [])

    old_regime, new_regime = compute_comparison(state)
    gross_salary = old_regime["gross_salary"]
    gross_source = old_regime["salary_source"]
    tds_paid = old_regime["salary_tds"]
    tds_source = old_regime["tds_source"]
    tds_cross_verified = old_regime["tds_cross_verified"]
    cg_tax = old_regime["capital_gains_tax"]

    audit.append(
        "n09_compute_taxes: gross {:,.0f} from {}, TDS {:,.0f} from {}".format(
            gross_salary, gross_source, tds_paid, tds_source
        )
    )

    if gross_salary <= 0:
        flags.append({
            "field": "gross_salary",
            "issue": "No salary figure could be read from the documents provided, so "
                     "the return shows no income. Upload Form 16 Part B, which "
                     "contains the salary breakup.",
            "severity": "error",
        })
    elif not (state.get("form16_partb") or {}).get("gross_salary"):
        flags.append({
            "field": "gross_salary",
            "issue": f"Salary of {gross_salary:,.0f} was taken from {gross_source} "
                     f"because Form 16 Part B was not provided. Allowances and "
                     f"exemptions such as HRA cannot be claimed without it.",
            "severity": "warning",
        })

    if (tds_paid > 0 and not tds_cross_verified
            and not any(f.get("field") == "form26as" for f in flags)):
        flags.append({
            "field": "tds_credit",
            "issue": f"TDS of {tds_paid:,.0f} was taken from Form 16 and could not be "
                     f"cross-checked against Form 26AS. Upload Form 26AS to confirm "
                     f"the credit the department actually holds.",
            "severity": "warning",
        })

    if cg_tax > 0:
        audit.append(f"n09_compute_taxes: capital gains tax {cg_tax:,.0f} added to both regimes")
    if old_regime.get("capital_gains_dates_assumed"):
        flags.append({
            "field": "capital_gains",
            "issue": "Your capital gains statement did not separate transactions "
                     "before and after 23 July 2024, when the rates changed. The "
                     "higher post-July rates were applied to all of them, so the "
                     "tax may be overstated if you sold earlier in the year. "
                     "Upload a statement that splits the year at that date.",
            "severity": "warning",
        })
    if old_regime.get("indexation_option_used"):
        audit.append(
            "n09_compute_taxes: property gain taxed at 20% with indexation rather "
            "than 12.5% without, being the lower of the two"
        )
    for label, regime in (("OLD", old_regime), ("NEW", new_regime)):
        if regime["surcharge_rate"] > 0:
            audit.append(
                "n09_compute_taxes: {} surcharge at {:.0%} = {:,.0f}{}".format(
                    label, regime["surcharge_rate"], regime["surcharge"],
                    " after marginal relief of {:,.0f}".format(regime["marginal_relief"])
                    if regime["marginal_relief"] > 0 else "",
                )
            )
    audit.append(
        "n09_compute_taxes: OLD taxable {:,.0f} liability {:,.0f} | "
        "NEW taxable {:,.0f} liability {:,.0f}".format(
            old_regime["taxable_income"], old_regime["total_tax_liability"],
            new_regime["taxable_income"], new_regime["total_tax_liability"],
        )
    )

    policy = for_state(state)
    flags = [dict(flag, issue=policy.document_label(flag["issue"])) for flag in flags]
    audit = [policy.document_label(line) for line in audit]
    return {
        "old_regime": old_regime,
        "new_regime": new_regime,
        "validation_flags": flags,
        "audit_trail": audit,
        "current_phase": "computation_done",
    }
