from tax.policies import for_state
from ocr.documents import verify_period
from pathlib import Path

from graph.state import ITRState
from ocr.extractor import extract_text_from_pdf


def ingest_documents(state: ITRState) -> dict:
    """Extracts raw text from every uploaded PDF.

    Only `messages` carries a reducer in ITRState, so every other list field
    has to be rebuilt explicitly -- returning a bare list would overwrite what
    earlier nodes wrote rather than appending to it.
    """
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    raw_documents = []

    paths = state.get("uploaded_file_paths") or []
    if not paths:
        errors.append("No files were uploaded for this session.")
        audit.append("n01_ingest: no uploaded files to process")
        return {
            "raw_documents": [],
            "errors": errors,
            "audit_trail": audit,
            "current_phase": "ingestion_complete",
        }

    policy = for_state(state)
    seen: set[str] = set()
    for path in paths:
        filename = Path(path).name
        text, method = extract_text_from_pdf(path)

        try:
            verify_period(text, policy)
            if text and text in seen:
                raise ValueError("Duplicate document. Upload each statement only once.")
            seen.add(text)
        except ValueError as exc:
            return {"validation_flags": [{"field": "documents", "severity": "error",
                                          "issue": f"{filename}: {exc}"}],
                    "current_phase": "validation_blocked"}
        raw_documents.append({
            "filename": filename,
            "raw_text": text,
            "extraction_method": method,
            "classified_as": None,
        })

        if method == "failed":
            errors.append(f"Could not extract any text from {filename}.")
            audit.append(f"n01_ingest: {filename} -> extraction FAILED")
        else:
            audit.append(f"n01_ingest: {filename} -> {method}, {len(text)} characters")

    audit.append(f"n01_ingest: processed {len(raw_documents)} document(s)")

    return {
        "raw_documents": raw_documents,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "ingestion_complete",
    }
