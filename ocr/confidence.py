from config import settings
from tax.deductions import STANDARD_DEDUCTION_NEW, STANDARD_DEDUCTION_OLD

MISSING_FIELD_PENALTY = 0.15
PLAUSIBILITY_PENALTY = 0.10

CRITICAL_FIELDS = {
    "form16b": ["gross_salary", "tds_as_per_form16"],
    "form16a": ["tds_total", "employee_pan"],
    "form26as": ["total_tds_salary", "pan"],
    "bank_statement": ["estimated_annual_gross"],
    "itr3_pl": ["gross_receipts", "net_profit"],
    "capital_gains": [],
    # Neither figure is individually required: a certificate states the salary
    # either monthly or annually, never both. That "one of" rule is checked as
    # a plausibility failure instead, since a critical-field list cannot
    # express it without penalising every valid certificate.
    "salary_certificate": ["employer_name"],
}


def _is_missing(value) -> bool:
    return value is None or value == "" or value == []


def _as_number(value):
    """NuExtract3 may return numbers as strings ("8,00,000"). Returns None if
    the value can't be read as a number."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _plausibility_failures(result: dict) -> list[str]:
    """Cross-field sanity checks. Only fires when the values needed are
    actually present -- a missing field is already penalised separately."""
    failures = []

    gross = _as_number(result.get("gross_salary"))
    if gross is not None and gross <= 0:
        failures.append("gross_salary must be greater than zero")

    tds = _as_number(result.get("tds_as_per_form16"))
    if tds is not None and gross is not None and gross > 0 and tds > gross:
        failures.append("TDS exceeds gross salary")

    # A Form 16 shows whichever regime the employer used for TDS, so either
    # standard deduction is legitimate -- only flag a third value.
    std = _as_number(result.get("standard_deduction"))
    valid_std = (STANDARD_DEDUCTION_OLD, STANDARD_DEDUCTION_NEW)
    if std is not None and std not in valid_std:
        failures.append(
            f"standard_deduction is {std:.0f}, expected "
            f"{STANDARD_DEDUCTION_OLD} (old regime) or "
            f"{STANDARD_DEDUCTION_NEW} (new regime)"
        )

    # A salary certificate that names no income figure at all is not usable as
    # proof of salary, however cleanly the rest of it extracted.
    if "gross_monthly_income" in result or "gross_annual_income" in result:
        monthly = _as_number(result.get("gross_monthly_income"))
        annual = _as_number(result.get("gross_annual_income"))
        if not (monthly and monthly > 0) and not (annual and annual > 0):
            failures.append("salary certificate states no gross income figure")

    return failures


def score_extraction(result: dict, doc_type: str) -> dict:
    """Scores an extraction and annotates it in place-style (returns a copy).

    Adds:
      extraction_confidence: float 0.0-1.0
      field_flags:           {field_name: "ok" | "warn" | "missing"}
      plausibility_issues:   list[str]
    """
    result = dict(result or {})
    score = 1.0

    critical = CRITICAL_FIELDS.get(doc_type, [])
    field_flags = {}

    for field in critical:
        if _is_missing(result.get(field)):
            field_flags[field] = "missing"
            score -= MISSING_FIELD_PENALTY
        else:
            field_flags[field] = "ok"

    failures = _plausibility_failures(result)
    score -= PLAUSIBILITY_PENALTY * len(failures)

    score = max(0.0, min(1.0, score))

    # Non-critical fields that came back empty are worth surfacing to the user
    # without costing confidence -- Form 16s legitimately leave many blank.
    for field, value in result.items():
        if field in field_flags:
            continue
        if _is_missing(value):
            field_flags[field] = "missing"
        elif score < settings.CONFIDENCE_THRESHOLD_WARN:
            field_flags[field] = "warn"
        else:
            field_flags[field] = "ok"

    result["extraction_confidence"] = score
    result["field_flags"] = field_flags
    result["plausibility_issues"] = failures
    return result
