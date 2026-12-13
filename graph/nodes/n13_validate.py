import json

from langgraph.types import interrupt

from agents.models import invoke_with_retry, local_validate, response_text
from graph.nodes.n04_verify import is_valid_pan
from graph.state import ITRState
from tax.deductions import (
    MAX_80C,
    MAX_80CCD_1B,
    MAX_80D_PARENTS_SENIOR,
    MAX_80D_SELF_FAMILY_SENIOR,
    MAX_SECTION_24,
)

CAPS = {
    "Section80C": MAX_80C,
    "Section80CCD1B": MAX_80CCD_1B,
    "Section80D_SelfFamily": MAX_80D_SELF_FAMILY_SENIOR,
    "Section80D_Parents": MAX_80D_PARENTS_SENIOR,
    "Section24b_HomeLoanInterest": MAX_SECTION_24,
}

ANOMALY_PROMPT = """You are auditing a computed Indian income tax return for FY 2025-26 \
before it is filed.

These facts are CORRECT BY CONSTRUCTION. Never flag any of them:
- AssessmentYear is always the financial year plus one. "2026-27" is the correct
  assessment year for financial year "2025-26". This is not a mismatch.
- TotalIncome equals GrossTotalIncome minus TotalChapterVIA. Their being different
  numbers is the expected result of applying deductions, not an error.
- TotalTaxLiability of 0 is normal and correct when TotalIncome is at or below
  Rs 5,00,000 under the old regime or Rs 12,00,000 under the new regime, because
  the Section 87A rebate cancels the tax.
- A RefundDue with zero tax liability is normal when TDS was already deducted.
- Every deduction figure has already been checked against its statutory cap by a
  separate rule engine. Do not re-check caps.
- Nil or zero values are legitimate. Absence of a deduction is not an anomaly.

Report ONLY something that is genuinely impossible or self-contradictory, such as a
negative income, tax far larger than income, or a figure that cannot be reconciled
with any other figure in the document.

{payload}

Reply with a JSON array of at most 3 objects, each with:
  "field"    - the field name that looks wrong
  "issue"    - one short sentence explaining what looks wrong
  "severity" - "warning" or "error"

Most returns are clean. If nothing is genuinely wrong, reply with exactly: []
Return raw JSON only, no markdown fences and no commentary.
"""


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _python_rules(state: ITRState) -> list[dict]:
    """Deterministic checks run first and are authoritative. The local model
    afterwards can only add advisory notes, never remove one of these."""
    flags = []
    payload = state.get("itr_json_payload") or {}
    filing = payload.get("FilingInformation") or {}
    income = payload.get("IncomeDetails") or {}
    via = payload.get("DeductionsVI_A") or {}
    computation = payload.get("TaxComputation") or {}
    taxes_paid = payload.get("TaxesPaid") or {}

    pan = filing.get("PAN")
    if not pan:
        flags.append({"field": "PAN", "issue": "No PAN could be determined for this return.",
                      "severity": "error"})
    elif not is_valid_pan(pan):
        flags.append({"field": "PAN", "issue": f"PAN '{pan}' is not in the format AAAAA9999A.",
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

    for field, cap in CAPS.items():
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
    if filing.get("TaxRegimeOpted") == "NEW" and _num(via.get("TotalChapterVIA")) > 0:
        flags.append({"field": "DeductionsVI_A",
                      "issue": "Chapter VI-A deductions are claimed under the new regime, "
                               "where they are not allowed.",
                      "severity": "error"})

    if state.get("tds_mismatch_detected"):
        amount = _num(state.get("tds_mismatch_amount"))
        flags.append({"field": "tds_credit",
                      "issue": f"Form 26AS shows {amount:,.0f} less TDS than Form 16; only the "
                               f"26AS amount is claimable.",
                      "severity": "warning"})

    return flags


def _parse_json_array(raw: str) -> list:
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:]
    start = text.find("[")
    if start == -1:
        return []
    try:
        parsed, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else []


def _llm_anomalies(state: ITRState) -> list[dict]:
    payload = state.get("itr_json_payload") or {}
    if not payload:
        return []
    try:
        raw = response_text(invoke_with_retry(
            local_validate,
            ANOMALY_PROMPT.format(payload=json.dumps(payload, indent=2)[:6000]),
        ))
    except Exception:
        return []

    flags = []
    for item in _parse_json_array(raw)[:3]:
        if not isinstance(item, dict) or not item.get("issue"):
            continue
        flags.append({
            "field": str(item.get("field") or "unknown"),
            "issue": str(item["issue"]),
            # The local model's opinion is advisory only -- it can never raise
            # an error severity that would block filing on its own.
            "severity": "warning",
            "source": "anomaly_model",
        })
    return flags


def validate_output(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    flags = list(state.get("validation_flags") or [])

    new_flags = _python_rules(state) + _llm_anomalies(state)
    flags.extend(new_flags)

    error_count = sum(1 for f in new_flags if f.get("severity") == "error")
    audit.append(
        f"n13_validate: {len(new_flags)} new flag(s), {error_count} of them errors"
    )

    low_conf = state.get("low_confidence_fields") or []
    already_confirmed = state.get("user_confirmed_low_confidence", False)

    # Bug 3 guard. low_confidence_fields stays populated after the user
    # confirms, so without this flag the node would re-interrupt forever.
    if low_conf and not already_confirmed:
        audit.append(f"n13_validate: asking the user to confirm {len(low_conf)} low-confidence field(s)")
        confirmed = interrupt({
            "type": "confidence_confirmation",
            "fields": low_conf,
            "message": "Please verify these extracted values before we finalise your ITR.",
        })

        corrections = confirmed if isinstance(confirmed, dict) else {}
        if corrections:
            audit.append(f"n13_validate: user corrected {len(corrections)} value(s)")
            for field, value in corrections.items():
                flags.append({
                    "field": str(field),
                    "issue": f"Value confirmed by the taxpayer as {value}.",
                    "severity": "info",
                })
        else:
            audit.append("n13_validate: user confirmed the extracted values as-is")

        return {
            "user_confirmed_low_confidence": True,
            "validation_flags": flags,
            "errors": errors,
            "audit_trail": audit,
            "current_phase": "validated",
        }

    if low_conf:
        audit.append("n13_validate: low-confidence fields already confirmed, not asking again")

    return {
        "validation_flags": flags,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "validated",
    }
