from ocr.documents import document_type
from pathlib import Path

from agents.models import local_classify, response_text
from graph.state import ITRState
from ocr.fallback_classify import classify_by_keywords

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
    model_failures = 0

    for doc in state.get("raw_documents") or []:
        text = doc.get("raw_text") or ""

        if not text.strip():
            classified.append(dict(doc, classified_as="unknown"))
            audit.append(f"n02_classify: {doc.get('filename')} -> unknown (no text)")
            continue

        identified = document_type(text)
        if identified:
            classified.append(dict(doc, classified_as=identified))
            continue

        if state.get("demo_mode"):
            classified.append(dict(doc, classified_as=classify_by_keywords(text) or "unknown"))
            continue

        label = None
        try:
            prompt = prompt_template.replace("{document_text}", text[:800])
            response = local_classify.invoke(prompt)
            label = _parse_label(response_text(response))
        except Exception as e:
            model_failures += 1
            errors.append(f"Classification model unavailable for {doc.get('filename')}: {e}")

        # Keywords take over when the model was unreachable or unsure. Leaving
        # a business document labelled "unknown" would route its owner down the
        # salaried track and hand them a return showing no income at all.
        if label in (None, "unknown"):
            guess = classify_by_keywords(text)
            if guess:
                reason = "model unavailable" if label is None else "model unsure"
                audit.append(
                    f"n02_classify: {doc.get('filename')} -> {guess} "
                    f"(by keywords, {reason})"
                )
                classified.append(dict(doc, classified_as=guess))
                continue
            label = "unknown"

        classified.append(dict(doc, classified_as=label))
        audit.append(f"n02_classify: {doc.get('filename')} -> {label}")

    result = {
        "raw_documents": classified,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "classification_complete",
    }

    # A local model outage changes what the taxpayer is told, so it has to be
    # visible. Severity depends on whether the fallback actually recovered the
    # document: an error flag blocks the whole return on the results page, and
    # a correctly keyword-classified filing does not deserve that. Only
    # documents left as "unknown" are genuinely unusable.
    if model_failures:
        flags = list(state.get("validation_flags") or [])
        unresolved = sum(1 for d in classified if d.get("classified_as") == "unknown")
        flags.append({
            "field": "document_classification",
            "issue": (
                f"The local document reader was unreachable for {model_failures} "
                f"document(s). "
                + (
                    f"{unresolved} could not be identified at all, so figures from "
                    f"them are missing. Start Ollama and run again."
                    if unresolved
                    else "They were identified by keyword instead, which is less "
                         "reliable than the reader. Start Ollama and run again to "
                         "confirm this return."
                )
            ),
            "severity": "error" if unresolved else "warning",
        })
        result["validation_flags"] = flags
        audit.append(
            f"n02_classify: local model unreachable for {model_failures} document(s), "
            f"{unresolved} left unidentified"
        )

    return result
