from graph.nodes._income import derive_gross_salary
from graph.state import ITRState

ITR1_INCOME_CEILING = 50_00_000


def _to_number(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return 0.0
    return 0.0


def _has_capital_gains(capital_gains) -> bool:
    if not capital_gains:
        return False
    return any(
        _to_number(v) > 0
        for k, v in capital_gains.items()
        if k not in ("extraction_confidence", "field_flags", "plausibility_issues")
    )


def select_itr_form(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])

    # Falls back to Form 16 Part A when Part B is absent; picking the wrong
    # form because income read as zero would be as wrong as the zero itself.
    gross, _source = derive_gross_salary(state)

    # ITR-1 (Sahaj) cannot report capital gains at all, regardless of how small
    # the income is, so the presence of any gain forces ITR-2.
    has_gains = _has_capital_gains(state.get("capital_gains"))

    if has_gains:
        form_type = "ITR-2"
        reason = "capital gains cannot be reported on ITR-1"
    elif gross > ITR1_INCOME_CEILING:
        form_type = "ITR-2"
        reason = f"gross income {gross:,.0f} exceeds the ITR-1 ceiling of {ITR1_INCOME_CEILING:,}"
    else:
        form_type = "ITR-1"
        reason = f"gross income {gross:,.0f} is within the ITR-1 ceiling"

    audit.append(f"n05_select_form: {form_type} selected -- {reason}")

    return {
        "itr_form_type": form_type,
        "audit_trail": audit,
        "current_phase": "form_selected",
    }
