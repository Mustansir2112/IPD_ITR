from pathlib import Path

from graph.state import ITRState
from ocr.confidence import score_extraction
from ocr.nuextract_client import extract_with_nuextract

TEMPLATE_PATH = (
    Path(__file__).parent.parent.parent.parent
    / "ocr" / "nuextract_templates" / "itr3_pl.json"
)

BUSINESS_DOC_LABELS = {"pl_statement", "balance_sheet", "tax_audit_report"}

_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}


def _num(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return None
    return None


def parse_financials(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    extraction_confidence = dict(state.get("extraction_confidence") or {})

    documents = [
        d for d in (state.get("raw_documents") or [])
        if (d.get("classified_as") or "") in BUSINESS_DOC_LABELS
        and (d.get("raw_text") or "").strip()
    ]

    if not documents:
        audit.append("nb02_parse_financials: no business documents to parse")
        return {
            "audit_trail": audit,
            "current_phase": "parsing_complete",
        }

    merged: dict = {}
    for doc in documents:
        raw = extract_with_nuextract(doc.get("raw_text") or "", TEMPLATE_PATH)
        if not raw:
            errors.append(f"Could not extract financial data from {doc.get('filename')}.")
            audit.append(f"nb02_parse_financials: {doc.get('filename')} returned no fields")
            continue

        scored = score_extraction(raw, "itr3_pl")
        extraction_confidence["itr3_pl"] = scored["extraction_confidence"]
        audit.append(
            f"nb02_parse_financials: {doc.get('filename')} -> "
            f"confidence {scored['extraction_confidence']:.2f}"
        )

        # Several documents may each carry part of the picture (a P&L has the
        # profit, a balance sheet does not). Keep the first non-empty value for
        # each field rather than letting a later blank overwrite a real one.
        for key, value in scored.items():
            if key in _SCORER_KEYS:
                continue
            if merged.get(key) in (None, "", []) and value not in (None, "", []):
                merged[key] = value

    if not merged:
        audit.append("nb02_parse_financials: no usable financial figures extracted")
        return {
            "extraction_confidence": extraction_confidence,
            "errors": errors,
            "audit_trail": audit,
            "current_phase": "parsing_complete",
        }

    gross_receipts = _num(merged.get("gross_receipts"))
    digital_receipts = _num(merged.get("digital_receipts"))
    cash_receipts = _num(merged.get("cash_receipts"))
    net_profit = _num(merged.get("net_profit"))

    # 44AD splits its rate by how receipts were collected, so the two halves
    # must add up. When only the total is known, assume digital -- the taxpayer
    # is asked to confirm during the presumptive opt-in.
    if gross_receipts is not None:
        if digital_receipts is None and cash_receipts is None:
            digital_receipts, cash_receipts = gross_receipts, 0.0
            audit.append(
                "nb02_parse_financials: receipt split not stated, assuming all digital "
                "pending confirmation"
            )
        elif digital_receipts is None:
            digital_receipts = max(0.0, gross_receipts - (cash_receipts or 0.0))
        elif cash_receipts is None:
            cash_receipts = max(0.0, gross_receipts - digital_receipts)
    elif digital_receipts is not None or cash_receipts is not None:
        gross_receipts = (digital_receipts or 0.0) + (cash_receipts or 0.0)

    audit.append(
        "nb02_parse_financials: gross receipts {}, net profit {}".format(
            f"{gross_receipts:,.0f}" if gross_receipts is not None else "unknown",
            f"{net_profit:,.0f}" if net_profit is not None else "unknown",
        )
    )

    result = {
        "pl_statement": merged,
        "gross_receipts": gross_receipts,
        "digital_receipts": digital_receipts,
        "cash_receipts": cash_receipts,
        "net_profit": net_profit,
        "extraction_confidence": extraction_confidence,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "parsing_complete",
    }

    # nb01 may not have been able to name the business; the P&L often can.
    nature = merged.get("business_type")
    if isinstance(nature, str) and nature.strip() and not state.get("business_type"):
        result["business_type"] = nature.strip().lower().replace(" ", "_")

    return result
