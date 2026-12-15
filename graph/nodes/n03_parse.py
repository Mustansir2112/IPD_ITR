import json
import re
from tax.money import optional_amount
from tax.policies import for_state
from tax.capital_gains import check_gains, normalise_capital_gains, verify_holding_dates
from ocr.documents import combine_employers, evidence, labelled_fields, verify_period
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
    "non_salary_tds": ("non_salary_tds.json", "non_salary_tds", "non_salary_certificate"),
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

    policy = for_state(state)
    provenance: list[dict] = []

    def blocked(reason):
        return {"current_phase": "validation_blocked", "evidence": provenance,
                "validation_flags": flags + [{"field": "documents", "severity": "error", "issue": reason}]}

    for doc in state.get("raw_documents") or []:
        label = doc.get("classified_as") or "unknown"
        text = doc.get("raw_text") or ""

        if label in ("supporting_proof", "balance_sheet", "tax_audit_report"):
            return blocked("This supporting document needs manual income and credit reconciliation.")
        if re.search(r"\b(?:capital loss|brought forward loss|carry.forward loss|virtual digital asset|lottery winnings)\b", text, re.I):
            return blocked("Loss set-off or unsupported special income requires manual review.")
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
            actual = template_file
            if not policy.assessment:
                actual = {"form16b": "form130_salary.json", "form16a": "form130_tds.json",
                          "form26as": "form168.json"}.get(doc_type, actual)
            if doc_type == "capital_gains" and not policy.split_gains:
                actual = "gains_annual.json"
            template = TEMPLATE_DIR / actual
            schema = json.loads(template.read_text(encoding="utf-8"))
            try:
                native, labels = labelled_fields(text, schema)
                raw = extract(text, template)
                if not raw and not native:
                    return blocked("Extraction failed. Supply a readable, itemised statement.")
                raw = dict(raw or {})
                for name, value in native.items():
                    previous = raw.get(name)
                    if previous not in (None, "", value) and schema[name].startswith("number"):
                        if optional_amount(previous) != value:
                            raise ValueError(f"Extracted {name} conflicts with the printed amount.")
                    raw[name] = value
                verify_period(text, policy, raw)
                for key, desc in schema.items():
                    if desc.startswith("number") and raw.get(key) is not None:
                        amount = optional_amount(raw[key])
                        if amount is not None and amount < 0:
                            raise ValueError("Negative values or loss set-off require manual review.")
                        raw[key] = amount
                if raw.get("net_taxable_salary") and not raw.get("gross_salary"):
                    raise ValueError("Supply gross salary before deductions. Adjusted salary alone is insufficient.")
                if raw.get("lta_exemption") and raw["lta_exemption"] > (raw.get("lta_received") or 0):
                    raise ValueError("Confirm the documented leave-travel exemption and allowance.")
                if raw.get("previous_employer_salary") or raw.get("other_exemptions"):
                    raise ValueError("Previous-employer salary or other exemptions need manual reconciliation.")
                if doc_type == "capital_gains":
                    verify_holding_dates(raw, policy)
                    gains = normalise_capital_gains(raw)
                    check_gains(gains, policy, state.get("resident", True))
                    if not any(v for k, v in gains.items() if "_ltcg" in k or "_stcg" in k) or gains.get("unsupported_gain"):
                        raise ValueError("Unclassified capital gains require manual review.")
                    if not policy.split_gains and (gains.get("equity_stcg") or gains.get("equity_ltcg")) and not gains.get("stt_paid"):
                        raise ValueError("Confirm holding period and STT eligibility for the equity statement.")
            except ValueError as exc:
                return blocked(str(exc))
            scored = score_extraction(raw, doc_type)
            confidence = scored["extraction_confidence"]

            provenance.extend(evidence(doc, raw, labels, policy, confidence))
            if state_field in parsed_fields:
                if state_field != "form16_partb":
                    return blocked("Duplicate or overlapping statements require manual reconciliation.")
                try:
                    scored = combine_employers(parsed_fields[state_field], scored)
                except ValueError as exc:
                    return blocked(str(exc))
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

    salary = parsed_fields.get("form16_partb") or {}
    certificate_salary = parsed_fields.get("salary_certificate") or {}
    if salary.get("gross_salary") and certificate_salary.get("gross_annual_income"):
        if salary["gross_salary"] != certificate_salary["gross_annual_income"]:
            return blocked("Annual gross salary differs across documents. Reconcile the employer records.")
    if salary.get("employers") and parsed_fields.get("form16_parta"):
        return blocked("Separate TDS pages for multiple employers need manual reconciliation.")
    if salary.get("other_deductions"):
        return blocked("Unclassified employer deductions require manual review.")
    certificate = parsed_fields.get("non_salary_certificate")
    if certificate:
        annual = parsed_fields.get("form26as") or {}
        if not certificate.get("pan") or certificate.get("pan") != annual.get("pan"):
            return blocked("Non-salary withholding needs a matching annual statement and PAN.")
        if not certificate.get("total_tds_non_salary") or (
            certificate["total_tds_non_salary"] != annual.get("total_tds_non_salary")
            or not annual.get("interest_income_reported")
            or certificate.get("amount_paid") != annual.get("interest_income_reported")
            or str(certificate.get("income_nature") or "").strip().lower() != "interest"
        ):
            return blocked("Reconcile the non-salary TDS certificate with the annual statement and income head.")
    result = {
        "evidence": provenance,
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
