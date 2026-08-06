from pathlib import Path

from agents.models import local_classify
from graph.state import ITRState

PROMPT_PATH = Path(__file__).parent.parent.parent / "ocr" / "nuextract_templates" / "classify.txt"

# Business document labels are included deliberately: nb02_parse_financials
# filters raw_documents for pl_statement / balance_sheet / tax_audit_report,
# so a classifier that could never emit them would leave the business track
# with nothing to parse.
VALID_LABELS = {
    "form16_parta",
    "form16_partb",
    "form26as",
    "bank_statement",
    "salary_slip",
    "pl_statement",
    "balance_sheet",
    "tax_audit_report",
    "capital_gains_statement",
    "unknown",
}


def _parse_label(response: str) -> str:
    """The model is asked for a bare label, but small models sometimes add
    punctuation or a stray sentence. Take the first token and keep it only if
    it is a label we actually recognise."""
    if not response:
        return "unknown"

    first = response.strip().split()[0] if response.strip().split() else ""
    cleaned = first.strip().strip(".,:;`\"'*").lower()

    if cleaned in VALID_LABELS:
        return cleaned

    # Fall back to scanning the whole reply for any known label before giving up.
    lowered = response.lower()
    for label in VALID_LABELS:
        if label != "unknown" and label in lowered:
            return label

    return "unknown"


def classify_documents(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    try:
        prompt_template = PROMPT_PATH.read_text(encoding="utf-8")
    except Exception as e:
        errors.append(f"Could not load the classification prompt: {e}")
        audit.append("n02_classify: prompt file unavailable, all documents marked unknown")
        docs = [dict(d, classified_as="unknown") for d in (state.get("raw_documents") or [])]
        return {
            "raw_documents": docs,
            "errors": errors,
            "audit_trail": audit,
            "current_phase": "classification_complete",
        }

    classified = []
    for doc in state.get("raw_documents") or []:
        text = doc.get("raw_text") or ""

        if not text.strip():
            label = "unknown"
        else:
            try:
                prompt = prompt_template.replace("{document_text}", text[:800])
                response = local_classify.invoke(prompt)
                label = _parse_label(getattr(response, "content", "") or "")
            except Exception as e:
                label = "unknown"
                errors.append(f"Classification failed for {doc.get('filename')}: {e}")

        classified.append(dict(doc, classified_as=label))
        audit.append(f"n02_classify: {doc.get('filename')} -> {label}")

    return {
        "raw_documents": classified,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "classification_complete",
    }
