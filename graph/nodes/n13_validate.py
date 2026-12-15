from tax.policies import for_state
from graph.nodes.n12_generate_json import DEDUCTION_FIELDS
from math import isclose

from tax.money import round_to_ten
from graph.nodes.n04_verify import is_valid_pan
from graph.state import ITRState
from tax.donations import donation_deduction

def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _python_rules(state: ITRState) -> list[dict]:
    """Validate source evidence and reconcile the exported arithmetic."""
    flags = []
    payload = state.get("itr_json_payload") or {}
    filing = payload.get("FilingInformation") or {}
    income = payload.get("IncomeDetails") or {}
    policy = for_state(state)
    via = payload.get("DeductionsVI_A") or {}
    if "Deductions" in payload:
        via = {k: payload["Deductions"].get(v, 0.) for k, v in DEDUCTION_FIELDS.items()}
    if payload.get("TaxPolicy", policy.metadata()) != policy.metadata():
        flags.append({"field": "policy_id", "severity": "error", "issue": "Tax policy mismatch."})
    computation = payload.get("TaxComputation") or {}
    taxes_paid = payload.get("TaxesPaid") or {}

    for channel in ("form16_parta", "form16_partb", "form26as", "salary_certificate"):
        document = state.get(channel)
        if not isinstance(document, dict):
            continue
        for year in ("assessment_year", "financial_year"):
            if document.get(year) and document[year] != state.get(year):
                flags.append({"field": year, "severity": "error",
                              "issue": f"The year on {channel} differs from the supported year."})

    for doc in state.get("raw_documents") or []:
        if not doc.get("raw_text") or doc.get("classified_as") == "unknown":
            flags.append({"field": "documents", "severity": "error",
                          "issue": "An uploaded document could not be read or classified."})
    if (state.get("final_tax_breakdown") or {}).get("capital_gains_dates_assumed"):
        flags.append({"field": "capital_gains", "severity": "error",
                      "issue": "Provide the transfer-period split for the capital gains."})
    pan = filing.get("PAN")
    if not pan:
        flags.append({"field": "PAN", "issue": "No PAN could be determined for this return.",
                      "severity": "error"})
    elif not is_valid_pan(pan):
        flags.append({"field": "PAN", "issue": "PAN format is invalid.",
                      "severity": "error"})

    taxable = _num(computation.get("TotalIncome"))
    if taxable < 0:
        flags.append({"field": "TotalIncome",
                      "issue": f"Taxable income is negative ({taxable:,.0f}).",
                      "severity": "error"})

    gross = _num(income.get("GrossSalary"))
    tds = _num(taxes_paid.get("TDSOnSalary"))
    if gross > 0 and tds > gross:
        flags.append({"field": "TDSOnSalary",
                      "issue": f"TDS of {tds:,.0f} exceeds gross salary of {gross:,.0f}.",
                      "severity": "error"})

    limits = policy.limits
    caps = {"Section80C": limits.investments, "Section80CCD1B": limits.additional_nps,
            "Section80D_SelfFamily": limits.senior_health, "Section80D_Parents": limits.senior_health,
            "Section24b_HomeLoanInterest": limits.housing}
    for field, cap in caps.items():
        claimed = _num(via.get(field))
        if claimed > cap:
            flags.append({"field": field,
                          "issue": f"{field} claims {claimed:,.0f}, above the statutory "
                                   f"maximum of {cap:,.0f}.",
                          "severity": "error"})

    if _num(computation.get("TotalTaxLiability")) < 0:
        flags.append({"field": "TotalTaxLiability",
                      "issue": "Total tax liability is negative.", "severity": "error"})

    # A new-regime return must not carry Chapter VI-A deductions.
    if filing.get("TaxRegimeOpted") == "NEW" and (
        _num(via.get("Section80CCD2")) != _num(via.get("TotalChapterVIA"))
        or _num(via.get("TotalChapterVIA")) != _num((state.get("final_tax_breakdown") or {}).get("employer_nps"))
        or any(_num(v) for k, v in via.items() if k not in {"TotalChapterVIA", "Section80CCD2"})
    ):
        flags.append({"field": "DeductionsVI_A",
                      "issue": "New-regime deductions differ from the allowed employer NPS "
                               "contribution.",
                      "severity": "error"})

    profile = state.get("deduction_profile") or {}
    if filing.get("TaxRegimeOpted") == "OLD":
        review = profile.get("donation_review")
        selected = state.get("final_tax_breakdown") or {}
        chapter = selected.get("chapter_via") or {}
        claimed = _num(chapter.get("donations_80g"))
        adjusted = _num(selected.get("gross_total_income")) - (
            _num(chapter.get("total")) - claimed
        )
        if (profile.get("donations_80g") and not review
                or claimed != donation_deduction(review, adjusted)
                or claimed != _num(via.get("Section80G_Donations"))):
            flags.append({"field": "80G", "severity": "error",
                          "issue": f"Confirm the Section {policy.sections['donations']} donation category or exclude it."})
    if state.get("capital_gains") and policy.split_gains and taxable <= policy.rebate[0] and computation.get("CapitalGainsTax"):
        flags.append({"field": "capital_gains", "severity": "error",
                      "issue": "Special-rate gains near the rebate threshold require manual review."})
    if policy.split_gains and state.get("capital_gains") and taxable > 20000000:
        flags.append({"field": "capital_gains", "severity": "error",
                      "issue": "Historical enhanced surcharge with special-rate income needs review."})
    if not policy.split_gains and state.get("capital_gains"):
        selected = state.get("final_tax_breakdown") or {}
        special = _num(selected.get("special_rate_income"))
        if any(special > threshold and threshold < taxable <= threshold * 1.15 for threshold, _ in policy.surcharge):
            flags.append({"field": "surcharge", "severity": "error",
                          "issue": "Mixed special-rate gains near a surcharge threshold need manual review."})
    if "RefundOrPayable" in payload:
        # Liability includes net surcharge (relief already deducted). The balance
        # can legitimately be zero or a refund even for a large liability.
        liability = _num(computation.get("TotalTaxLiability"))
        components = sum(_num(computation.get(k)) for k in (
            "TaxAfterRebate", "CapitalGainsTax", "Surcharge", "HealthAndEducationCess"
        ))
        credits = _num(taxes_paid.get("TotalTaxesPaid"))
        payments = sum(_num(taxes_paid.get(k)) for k in (
            "TDSOnSalary", "TDSOther", "TCS", "AdvanceTax", "SelfAssessmentTax"
        ))
        # Individual exported amounts round to paise. Four independently
        # rounded entries can differ from their rounded sum by up to two paise.
        # Use unrounded inputs for the final statutory rounding boundary.
        selected = state.get("final_tax_breakdown") or {}
        if selected:
            net = round_to_ten(_num(selected.get("total_tax_liability"))
                               - _num(selected.get("tds_already_paid"))
                               - _num(selected.get("advance_tax_paid"))
                               - _num(selected.get("tcs")))
        else:
            net = round_to_ten(liability - credits)
        position = payload["RefundOrPayable"]
        if not isclose(liability, components, rel_tol=0, abs_tol=0.020001):
            flags.append({"field": "TotalTaxLiability", "severity": "error",
                          "issue": "Tax components do not add up to the draft liability."})
        if not isclose(credits, payments, rel_tol=0, abs_tol=0.005):
            flags.append({"field": "TotalTaxesPaid", "severity": "error",
                          "issue": "Tax payments do not add up to the draft credit."})
        if (position.get("NetTaxPayable") != max(0, net)
                or position.get("RefundDue") != max(0, -net)
                or position.get("Status") != ("PAYABLE" if net > 0 else "REFUND" if net < 0 else "NIL")):
            flags.append({"field": "RefundOrPayable", "severity": "error",
                          "issue": "The final balance does not match liability less tax credits."})
    return flags


def validate_output(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    flags = list(state.get("validation_flags") or [])

    new_flags = _python_rules(state)
    flags.extend(new_flags)

    error_count = sum(1 for f in new_flags if f.get("severity") == "error")
    audit.append(
        f"n13_validate: {len(new_flags)} new flag(s), {error_count} of them errors"
    )

    return {
        "validation_flags": flags,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "validated",
    }
