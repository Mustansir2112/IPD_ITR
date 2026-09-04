import re

from graph.state import ITRState

PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def is_valid_pan(pan) -> bool:
    if not pan or not isinstance(pan, str):
        return False
    return bool(PAN_PATTERN.match(pan.strip().upper()))


def verify_identity(state: ITRState) -> dict:
    """Pulls the PAN out of whichever documents carry it and cross-checks them.

    Every document may legitimately be absent -- a business taxpayer has no
    Form 16 at all -- so each lookup is guarded with `or {}`.
    """
    audit = list(state.get("audit_trail") or [])
    flags = list(state.get("validation_flags") or [])

    form16_parta = state.get("form16_parta") or {}
    form16_partb = state.get("form16_partb") or {}
    form26as = state.get("form26as") or {}

    # A business taxpayer's PAN comes from the P&L, but this node runs before
    # nb02 parses it, so pl_statement is always empty here. nb02 adopts that PAN
    # itself once it has one. Listing it here would be dead code that reads as
    # working cover.
    candidates = {
        "form16_parta": form16_parta.get("employee_pan"),
        "form26as": form26as.get("pan"),
        "form16_partb": form16_partb.get("employee_pan"),
    }

    valid = {}
    for source, raw in candidates.items():
        if raw is None:
            continue
        pan = str(raw).strip().upper()
        if is_valid_pan(pan):
            valid[source] = pan
        else:
            flags.append({
                "field": f"{source}.pan",
                "issue": f"PAN '{raw}' is not in the format AAAAA9999A",
                "severity": "warning",
            })
            audit.append(f"n04_verify: {source} PAN '{raw}' failed format check")

    if not valid:
        audit.append("n04_verify: no valid PAN found in any document")
        return {
            "user_pan": None,
            "identity_verified": False,
            "validation_flags": flags,
            "audit_trail": audit,
            "current_phase": "identity_verified",
        }

    distinct = set(valid.values())
    # Form 26AS is the department's own record, so prefer it when sources
    # disagree -- that is the PAN the return will be matched against.
    user_pan = valid.get("form26as") or next(iter(valid.values()))

    if len(distinct) > 1:
        flags.append({
            "field": "user_pan",
            "issue": f"Documents show different PANs: {', '.join(sorted(distinct))}",
            "severity": "error",
        })
        audit.append(f"n04_verify: PAN mismatch across documents {sorted(distinct)}")
        return {
            "user_pan": user_pan,
            "identity_verified": False,
            "validation_flags": flags,
            "audit_trail": audit,
            "current_phase": "identity_verified",
        }

    audit.append(
        f"n04_verify: PAN {user_pan} verified from {', '.join(sorted(valid))}"
    )
    return {
        "user_pan": user_pan,
        "identity_verified": True,
        "validation_flags": flags,
        "audit_trail": audit,
        "current_phase": "identity_verified",
    }
