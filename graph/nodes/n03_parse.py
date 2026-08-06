from pathlib import Path

from config import settings
from graph.state import ITRState
from ocr.confidence import score_extraction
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
}

# Bookkeeping keys the scorer adds -- never surface these to the user as though
# they were extracted fields needing confirmation.
_SCORER_KEYS = {"extraction_confidence", "field_flags", "plausibility_issues"}


def parse_documents(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    parsed_fields: dict = {}
    extraction_confidence: dict = dict(state.get("extraction_confidence") or {})
    low_confidence_fields = list(state.get("low_confidence_fields") or [])

    for doc in state.get("raw_documents") or []:
        label = doc.get("classified_as") or "unknown"
        routing = DOC_ROUTING.get(label)

        if routing is None:
            audit.append(f"n03_parse: skipped {doc.get('filename')} (type '{label}')")
            continue

        template_file, doc_type, state_field = routing
        text = doc.get("raw_text") or ""
        if not text.strip():
            audit.append(f"n03_parse: skipped {doc.get('filename')} (no text extracted)")
            continue

        raw = extract_with_nuextract(text, TEMPLATE_DIR / template_file)
        if not raw:
            errors.append(f"Field extraction returned nothing for {doc.get('filename')}.")
            audit.append(f"n03_parse: {doc.get('filename')} -> extraction returned no fields")
            continue

        scored = score_extraction(raw, doc_type)
        confidence = scored["extraction_confidence"]

        parsed_fields[state_field] = scored
        extraction_confidence[doc_type] = confidence

        # Only fields on a document we are not confident about need the user's
        # eyes -- flagging every blank field on a clean extraction would bury
        # the real problems in n13.
        if confidence < settings.CONFIDENCE_THRESHOLD_WARN:
            for field, flag in (scored.get("field_flags") or {}).items():
                if field in _SCORER_KEYS or flag == "ok":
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
        "form16_available": parsed_fields.get("form16_partb") is not None,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "parsing_complete",
    }
    result.update(parsed_fields)
    return result
