from graph.state import ITRState

# Rounding differences of a few rupees between documents are normal and not
# worth alarming the taxpayer about.
TOLERANCE = 100.0


def _to_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return None
    return None


def reconcile_tds(state: ITRState) -> dict:
    """Cross-checks the TDS figure across Form 16 Part A, Part B and Form 26AS.

    Form 26AS is authoritative because it is the department's own record of
    what was actually deposited against the taxpayer's PAN. If Form 16 claims
    more TDS than 26AS shows, the taxpayer cannot claim the difference and
    would face a demand -- that is the case worth flagging loudly.
    """
    audit = list(state.get("audit_trail") or [])
    flags = list(state.get("validation_flags") or [])

    parta = state.get("form16_parta") or {}
    partb = state.get("form16_partb") or {}
    form26as = state.get("form26as") or {}

    sources = {
        "Form 16 Part A": _to_number(parta.get("tds_total")),
        "Form 16 Part B": _to_number(partb.get("tds_as_per_form16")),
        "Form 26AS": _to_number(form26as.get("total_tds_salary")),
    }
    available = {k: v for k, v in sources.items() if v is not None}

    if not available:
        audit.append("n08_reconcile_tds: no TDS figure found in any document")
        return {
            "tds_mismatch_detected": False,
            "tds_mismatch_amount": None,
            "validation_flags": flags,
            "audit_trail": audit,
            "current_phase": "reconciliation_done",
        }

    audit.append(
        "n08_reconcile_tds: "
        + ", ".join(f"{k} = {v:,.0f}" for k, v in available.items())
    )

    names = list(available)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            diff = abs(available[a] - available[b])
            if diff > TOLERANCE:
                flags.append({
                    "field": "tds",
                    "issue": f"{a} shows {available[a]:,.0f} but {b} shows {available[b]:,.0f}"
                             f" (difference {diff:,.0f})",
                    "severity": "warning",
                })
                audit.append(f"n08_reconcile_tds: {a} and {b} differ by {diff:,.0f}")

    form26as_tds = available.get("Form 26AS")
    form16_values = [v for k, v in available.items() if k != "Form 26AS"]

    mismatch_detected = False
    mismatch_amount = None

    if form26as_tds is not None and form16_values:
        highest_form16 = max(form16_values)
        shortfall = highest_form16 - form26as_tds
        if shortfall > TOLERANCE:
            mismatch_detected = True
            mismatch_amount = shortfall
            flags.append({
                "field": "tds_credit",
                "issue": f"Form 26AS shows {shortfall:,.0f} less TDS than Form 16. Only the "
                         f"26AS amount can be claimed, so expect a higher tax payable. "
                         f"Ask your employer to correct their TDS return.",
                "severity": "error",
            })
            audit.append(
                f"n08_reconcile_tds: 26AS is short by {shortfall:,.0f} -- credit will be limited"
            )
        elif form26as_tds - highest_form16 > TOLERANCE:
            audit.append(
                "n08_reconcile_tds: 26AS shows more TDS than Form 16 "
                "(likely TDS from another deductor), full 26AS credit applies"
            )
    elif form26as_tds is None:
        flags.append({
            "field": "form26as",
            "issue": "Form 26AS was not provided, so the TDS claimed could not be verified "
                     "against the department's records.",
            "severity": "warning",
        })
        audit.append("n08_reconcile_tds: no Form 26AS to verify against")

    return {
        "tds_mismatch_detected": mismatch_detected,
        "tds_mismatch_amount": mismatch_amount,
        "validation_flags": flags,
        "audit_trail": audit,
        "current_phase": "reconciliation_done",
    }
