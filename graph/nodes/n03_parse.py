from pathlib import Path

from config import settings
from graph.state import ITRState
from ocr.confidence import CRITICAL_FIELDS, score_extraction
from ocr.nuextract_client import extract_with_nuextract

TEMPLATE_DIR = Path(__file__).parent.parent.parent / "ocr" / "nuextract_templates"

# Maps a classified document type to (template file, doc_type key used by the
# confidence scorer, state field it populates). Business documents are absent
# on purpose -- nb02_parse_financials handles those on the business track.
DOC_ROUTING = {
    "form16_parta":            ("form16a.json",       "form16a",        "form16_parta"),
    "form16_partb":            ("form16b.json",       "form16b",        "form16_partb"),
    "form26as":                ("form26as.json",      "form26as",       "form26as"),
    "bank_statement":          ("bank_statement.json", "bank_statement", "bank_analysis"),
    "capital_gains_statement": ("capital_gains.json", "capital_gains",  "capital_gains"),
    # A salary slip or employer's salary certificate. It was previously left
    # unrouted, so a taxpayer whose employer issued no Form 16 had their only
    # proof of salary skipped and filed a return showing nil income.
    "salary_slip":             ("salary_certificate.json", "salary_certificate",
                                "salary_certificate"),
}

# Bookkeeping keys the scorer adds -- never surface these to the user as though
# they were extracted fields needing confirmation.
_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}

# Phrases that appear on ONLY one half of a Form 16, used to detect a combined
# document. "tan of deductor" and "certificate under section 203" were removed
# from the Part A list: both also appear in the standard Part B (Annexure)
# header, so they false-positived on Part-B-only documents and caused a bogus
# Part A extraction to overwrite a good one.
_PART_MARKERS = {
    "form16_parta": ("quarterly statements", "amount paid / credited",
                     "amount paid/credited", "challan identification",
                     "book identification", "tax deposited"),
    "form16_partb": ("section 17(1)", "gross salary", "chapter vi-a",
                     "allowances exempt", "deductions under section 16"),
}


def _contains_part(text: str, part: str) -> bool:
    lowered = text.lower()
    return sum(1 for marker in _PART_MARKERS[part] if marker in lowered) >= 2


def parse_documents(state: ITRState) -> dict:
    extract = extract_with_nuextract
    if state.get("demo_mode"):
        from demo.fixtures import extracted_fields
        extract = extracted_fields
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    flags = list(state.get("validation_flags") or [])
    parsed_fields: dict = {}
    extraction_confidence: dict = dict(state.get("extraction_confidence") or {})
    low_confidence_fields = list(state.get("low_confidence_fields") or [])

    for doc in state.get("raw_documents") or []:
        label = doc.get("classified_as") or "unknown"
        text = doc.get("raw_text") or ""

        routings = []
        if label in DOC_ROUTING:
            routings.append(DOC_ROUTING[label])

        # Indian employers almost always issue Form 16 as a single PDF holding
        # Part A and Part B together. The classifier can only return one label,
        # so extracting with that label's template alone silently discards the
        # other half -- for a combined document labelled Part A, that means
        # losing the entire salary breakup: perquisites, Section 10 exemptions
        # and the employer's Chapter VI-A figures.
        if label in ("form16_parta", "form16_partb") and text.strip():
            other = "form16_partb" if label == "form16_parta" else "form16_parta"
            if _contains_part(text, other):
                routings.append(DOC_ROUTING[other])
                audit.append(
                    f"n03_parse: {doc.get('filename')} contains both parts of Form 16, "
                    f"extracting {other} as well"
                )

        if not routings:
            audit.append(f"n03_parse: skipped {doc.get('filename')} (type '{label}')")
            continue
        if not text.strip():
            audit.append(f"n03_parse: skipped {doc.get('filename')} (no text extracted)")
            continue

        for template_file, doc_type, state_field in routings:
            raw = extract(text, TEMPLATE_DIR / template_file)
            if not raw:
                flags.append({"field": state_field, "severity": "error",
                              "issue": "Field extraction failed for a recognized document."})
                errors.append(f"Field extraction returned nothing for {doc.get('filename')}.")
                audit.append(
                    f"n03_parse: {doc.get('filename')} -> {doc_type} extraction returned no fields"
                )
                continue

            scored = score_extraction(raw, doc_type)
            confidence = scored["extraction_confidence"]

            if state_field in parsed_fields:
                flags.append({"field": state_field, "severity": "error",
                              "issue": "Multiple records of the same type require manual reconciliation."})
                continue
            parsed_fields[state_field] = scored
            extraction_confidence[doc_type] = confidence

            # Only fields on a document we are not confident about need the
            # user's eyes -- flagging every blank field on a clean extraction
            # would bury the real problems in n13.
            is_business_bank = doc_type == "bank_statement" and any(
                d.get("classified_as") == "pl_statement" for d in state.get("raw_documents") or []
            )
            if not is_business_bank:
                for field, flag in (scored.get("field_flags") or {}).items():
                    if field in _SCORER_KEYS or flag == "ok" or (
                        confidence >= settings.CONFIDENCE_THRESHOLD_WARN and field not in CRITICAL_FIELDS.get(doc_type, [])
                    ):
                        continue
                    entry = f"{doc_type}.{field}"
                    if entry not in low_confidence_fields:
                        low_confidence_fields.append(entry)

            audit.append(
                f"n03_parse: {doc.get('filename')} -> {doc_type}, confidence {confidence:.2f}"
            )
            for issue in scored.get("plausibility_issues") or []:
                audit.append(f"n03_parse: {doc_type} plausibility check -- {issue}")

    result = {
        "extraction_confidence": extraction_confidence,
        "low_confidence_fields": low_confidence_fields,
        "validation_flags": flags,
        "form16_available": parsed_fields.get("form16_partb") is not None,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "parsing_complete",
    }
    result.update(parsed_fields)
    return result
