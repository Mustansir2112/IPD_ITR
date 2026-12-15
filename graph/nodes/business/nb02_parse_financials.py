from ocr.documents import evidence
from tax.policies import for_state
from pathlib import Path

from graph.nodes.n04_verify import is_valid_pan
from graph.state import ITRState
from ocr.confidence import score_extraction
from ocr.fallback_classify import looks_like_business_document
from ocr.nuextract_client import extract_with_nuextract
from tax.money import optional_amount

TEMPLATE_PATH = (
    Path(__file__).parent.parent.parent.parent
    / "ocr" / "nuextract_templates" / "itr3_pl.json"
)

BUSINESS_DOC_LABELS = {"pl_statement", "balance_sheet", "tax_audit_report"}

_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}




def parse_financials(state: ITRState) -> dict:
    extract = extract_with_nuextract
    if state.get("demo_mode"):
        from demo.fixtures import extracted_fields
        extract = extracted_fields
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    extraction_confidence = dict(state.get("extraction_confidence") or {})

    # Mirrors nb01: an unrecognised document whose text reads like a P&L is
    # parsed anyway, so a classifier miss does not silently drop the income.
    documents = [
        d for d in (state.get("raw_documents") or [])
        if (d.get("raw_text") or "").strip()
        and (
            (d.get("classified_as") or "") in BUSINESS_DOC_LABELS
            or (
                (d.get("classified_as") or "unknown") == "unknown"
                and looks_like_business_document(d.get("raw_text") or "")
            )
        )
    ]

    if not documents:
        audit.append("nb02_parse_financials: no business documents to parse")
        return {
            "audit_trail": audit,
            "current_phase": "parsing_complete",
        }

    flags = list(state.get("validation_flags") or [])
    merged: dict = {}
    sources = list(state.get("evidence") or [])
    for doc in documents:
        raw = extract(doc.get("raw_text") or "", TEMPLATE_PATH)
        if not raw:
            flags.append({"field": "pl_statement", "severity": "error",
                          "issue": "Business document extraction failed."})
            errors.append(f"Could not extract financial data from {doc.get('filename')}.")
            audit.append(f"nb02_parse_financials: {doc.get('filename')} returned no fields")
            continue

        pan = raw.get("proprietor_pan")
        known_pan = state.get("user_pan") or merged.get("proprietor_pan")
        if pan and known_pan and str(pan).strip().upper() != str(known_pan).strip().upper():
            flags.append({"field": "user_pan", "severity": "error",
                          "issue": "Business documents show inconsistent taxpayer identities."})
        scored = score_extraction(raw, "itr3_pl")
        sources.extend(evidence(doc, raw, {}, for_state(state), scored["extraction_confidence"]))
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
            if key in ("gross_receipts", "cash_receipts", "digital_receipts", "net_profit") and (
                merged.get(key) is not None and value is not None and
                optional_amount(merged[key]) != optional_amount(value)
            ):
                flags.append({"field": key, "severity": "error",
                              "issue": "Business documents disagree. Reconcile the figures before proceeding."})
            if merged.get(key) in (None, "", []) and value not in (None, "", []):
                merged[key] = value

    if not merged:
        audit.append("nb02_parse_financials: no usable financial figures extracted")
        return {
            "validation_flags": flags,
            "extraction_confidence": extraction_confidence,
            "errors": errors,
            "audit_trail": audit,
            "current_phase": "parsing_complete",
        }

    gross_receipts = optional_amount(merged.get("gross_receipts"))
    digital_receipts = optional_amount(merged.get("digital_receipts"))
    cash_receipts = optional_amount(merged.get("cash_receipts"))
    net_profit = optional_amount(merged.get("net_profit"))
    total_expenses = optional_amount(merged.get("total_expenses"))

    # A turnover register or revenue summary states receipts and expenses but
    # never names a "net profit" line, so the figure came back as None and the
    # taxpayer's actual profit was simply lost -- nb04 then fell back to the
    # presumptive estimate with no actual figure to compare it against. The
    # subtraction is arithmetic, so it belongs here rather than in a prompt.
    if net_profit is None and gross_receipts is not None and total_expenses is not None:
        net_profit = gross_receipts - total_expenses
        merged["net_profit"] = net_profit
        audit.append(
            "nb02_parse_financials: net profit not stated, derived as receipts "
            f"{gross_receipts:,.0f} less expenses {total_expenses:,.0f} "
            f"= {net_profit:,.0f}"
        )

    # A residual can be derived only when the total and one component exist.
    if gross_receipts is not None:
        if cash_receipts is not None and digital_receipts is None:
            digital_receipts = gross_receipts - cash_receipts
        elif digital_receipts is not None and cash_receipts is None:
            cash_receipts = gross_receipts - digital_receipts
    elif digital_receipts is not None and cash_receipts is not None:
        gross_receipts = digital_receipts + cash_receipts

    audit.append(
        "nb02_parse_financials: gross receipts {}, net profit {}".format(
            f"{gross_receipts:,.0f}" if gross_receipts is not None else "unknown",
            f"{net_profit:,.0f}" if net_profit is not None else "unknown",
        )
    )

    result = {
        "evidence": sources,
        "pl_statement": merged,
        "validation_flags": flags,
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

    # n04_verify runs before this node, so a business taxpayer with no salary
    # document has no PAN by then and their return is flagged unfilable. If the
    # P&L carries one, adopt it here.
    if not state.get("user_pan"):
        candidate = merged.get("proprietor_pan")
        if is_valid_pan(candidate):
            pan = str(candidate).strip().upper()
            result["user_pan"] = pan
            result["identity_verified"] = True
            audit.append("nb02_parse_financials: identity obtained from P&L")

    return result
