import json
import re

from agents.models import activity_reader, invoke_with_retry, response_text
from graph.state import ITRState
from ocr.fallback_classify import looks_like_business_document
from tax.business import _44ADA_SPECIFIED_PROFESSIONS as _44ADA_PROFESSIONS

SALARY_DOCS = {"form16_parta", "form16_partb", "salary_slip"}
BUSINESS_DOCS = {"pl_statement", "balance_sheet", "tax_audit_report"}

VALID_TAXPAYER_TYPES = {"salaried", "business", "professional", "mixed"}

# Matches the profession list Section 44ADA recognises, plus a generic bucket.
# nb03 reads business_type to decide 44AD versus 44ADA eligibility, so this
# node must write it -- nothing else in the graph does.
KNOWN_BUSINESS_TYPES = {
    "legal", "medical", "engineering", "architecture", "accountancy",
    "technical_consultancy", "interior_decoration", "authorized_representative",
    "film_artist", "company_secretary", "it_professional",
    "trader", "retailer", "manufacturer", "contractor", "commission_agent",
    "insurance_agent", "lottery_agent", "transporter", "other",
}

# business_type decides 44AD (6-8% of turnover) versus 44ADA (50% of receipts),
# so getting it wrong understates a professional's income by a factor of six.
# Keyword matching runs first and wins: it is deterministic, and the model was
# observed returning "other" for an obvious "medical practice".
_TYPE_KEYWORDS = [
    ("medical", ("doctor", "medical", "physician", "clinic", "dentist", "surgeon",
                 "hospital", "nursing", "pathology", "radiolog")),
    ("legal", ("lawyer", "legal", "advocate", "attorney", "solicitor", "law firm")),
    # "audit" is deliberately NOT here. Every audited business uploads an audit
    # report, and the word appears in its text and usually its filename -- so
    # matching on it labelled ordinary traders as an accountancy PROFESSION and
    # taxed them under 44ADA at 50% of receipts instead of 44AD at 6-8%. On a
    # 68 lakh turnover that is the difference between 4.1 and 34.2 lakh of
    # declared income. The report proves the business was audited, not that it
    # performs audits.
    ("accountancy", ("accountant", "accountancy", "chartered accountancy firm",
                     "bookkeep", "taxation service")),
    ("architecture", ("architect",)),
    ("interior_decoration", ("interior decorat", "interior design")),
    ("company_secretary", ("company secretary",)),
    ("film_artist", ("film artist", "actor", "cinematograph")),
    ("it_professional", ("software", "it consult", "information technology", "programmer",
                         "web develop", "app develop", "data scien")),
    ("technical_consultancy", ("technical consult", "consultancy", "consulting", "consultant")),
    ("engineering", ("engineer",)),
    ("insurance_agent", ("insurance agent", "insurance commission")),
    ("commission_agent", ("commission agent", "brokerage", "broker")),
    ("transporter", ("transport", "goods carriage", "trucking", "logistics")),
    ("manufacturer", ("manufactur", "factory", "production unit")),
    ("contractor", ("contractor", "construction")),
    ("retailer", ("retail", "shop", "store", "kirana")),
    ("trader", ("trading", "trader", "wholesale", "distribut")),
]


def _keyword_business_type(*sources) -> str | None:
    haystack = "\n".join(str(s) for s in sources if s).lower()
    if not haystack.strip():
        return None
    # An explicit activity line outranks incidental words in costs, footers
    # and filenames (e.g. a trader who paid for accounting software).
    declared = re.findall(
        r"(?im)^[ \t]*(?:nature of (?:business|profession)|business activity|business type)"
        r"(?:[ \t]*[:|=-][ \t]*|[ \t]+)([^\r\n|]+)",
        haystack,
    )
    for text in (" ".join(declared), haystack):
        for business_type, keywords in _TYPE_KEYWORDS:
            if any(k in text for k in keywords):
                return business_type
    return None


CLASSIFY_PROMPT = """Identify the line of business of an Indian taxpayer for the stated income period \
from the documents they uploaded.

DOCUMENTS UPLOADED:
{documents}

SALARY DATA FOUND:
{salary}

BUSINESS DOCUMENTS:
{business}

Return ONLY a JSON object with exactly this one key:

{{
  "business_type": one of {business_types}
}}

Guidance:
- Choose the value that best describes the nature of the work, reading the business
  name and the description of activities in the text excerpt.
- Professions such as legal, medical, engineering, architecture, accountancy,
  technical consultancy, interior decoration, film artist, company secretary and
  IT professional are taxed differently from trading or manufacturing, so pick the
  specific profession rather than a generic label whenever the text supports it.
- Use "other" only when the nature of the work genuinely cannot be determined.

Return raw JSON only, no markdown fences and no commentary.
"""


def _parse_json_object(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:]
    start = text.find("{")
    if start == -1:
        return {}
    try:
        parsed, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def classify_business(state: ITRState) -> dict:
    """Decides which track the taxpayer belongs on.

    GUARD: form16_partb may legitimately be absent -- a pure business taxpayer
    has no Form 16 at all -- so it is always read with `or {}`.
    """
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    form16b = state.get("form16_partb") or {}
    documents = state.get("raw_documents") or []

    labels = [d.get("classified_as") or "unknown" for d in documents]
    has_salary_doc = any(label in SALARY_DOCS for label in labels)
    has_salary_figure = bool(form16b.get("gross_salary"))

    # A document the classifier could not name still counts as business income
    # if its text says so. Without this, one unrecognised P&L is enough to send
    # a business taxpayer down the salaried track and zero out their income.
    has_business_doc = any(label in BUSINESS_DOCS for label in labels) or any(
        (d.get("classified_as") or "unknown") == "unknown"
        and looks_like_business_document(d.get("raw_text") or "")
        for d in documents
    )

    # Deterministic shortcut: with no business documents at all there is nothing
    # for a model to reason about, and spending a cloud call to be told
    # "salaried" would just add latency and a failure mode.
    if not has_business_doc:
        taxpayer_type = "salaried"
        business_type = "other"
        audit.append("nb01_classify_business: no business documents found -> salaried track")
        return {
            "taxpayer_type": taxpayer_type,
            "business_type": business_type,
            "audit_trail": audit,
            "current_phase": "identity_verified",
        }

    # nb01 is the router, so it runs BEFORE nb02 parses the financials. That
    # means gross_receipts, net_profit and pl_statement are all still None
    # here, and a model asked to reason over nulls answers "salaried" even
    # with a profit and loss statement in front of it. The document labels are
    # the only trustworthy evidence at this point, so taxpayer_type is decided
    # from them and the model is used only to name the line of business.
    pl = state.get("pl_statement") or {}
    # Must include the unknown-but-business-looking documents that widened
    # has_business_doc above. Filtering to BUSINESS_DOCS alone left the model
    # with no text for an unrecognised P&L, so business_type fell back to
    # "other" and a professional was taxed under 44AD at 6-8% of turnover
    # instead of 44ADA at 50% of receipts.
    business_text = " ".join(
        (d.get("raw_text") or "")[:600]
        for d in documents
        if (d.get("classified_as") or "") in BUSINESS_DOCS
        or (
            (d.get("classified_as") or "unknown") == "unknown"
            and looks_like_business_document(d.get("raw_text") or "")
        )
    )

    prompt = CLASSIFY_PROMPT.format(
        documents="\n".join(f"- {d.get('filename')} classified as {d.get('classified_as')}"
                            for d in documents) or "- none",
        salary=json.dumps({
            "gross_salary": form16b.get("gross_salary"),
            "has_form16": bool(form16b),
        }),
        business=json.dumps({
            "documents_present": sorted({str(d.get("classified_as")) for d in documents}),
            "text_excerpt": business_text[:1200],
        }),
        business_types=sorted(KNOWN_BUSINESS_TYPES),
    )

    business_type = None
    if not state.get("demo_mode"):
        try:
            parsed = _parse_json_object(response_text(invoke_with_retry(activity_reader, prompt)))
            candidate_bt = str(parsed.get("business_type", "")).strip().lower().replace(" ", "_")
            if candidate_bt in KNOWN_BUSINESS_TYPES:
                business_type = candidate_bt
        except Exception as e:
            errors.append(f"Business classification failed: {e}")
            audit.append(f"nb01_classify_business: LLM call failed ({type(e).__name__}), using document rules")

    # Keyword evidence overrides the model. It is deterministic and the model
    # has been seen answering "other" for an unambiguous "medical practice",
    # which would silently move a professional from 44ADA onto 44AD.
    keyword_type = _keyword_business_type(
        business_text, pl.get("business_type"), pl.get("business_name"),
        *(d.get("filename") for d in documents),
    )
    if keyword_type and keyword_type != business_type:
        if business_type not in (None, "other"):
            audit.append(
                f"nb01_classify_business: overriding model's '{business_type}' with "
                f"'{keyword_type}' from document keywords"
            )
        business_type = keyword_type

    if business_type is None:
        business_type = "other"

    # taxpayer_type is decided from evidence, not asked of the model. Reaching
    # this point means a business document exists, so the only questions are
    # whether salary sits alongside it and whether the work is a Section
    # 44AA(1) profession -- both of which are answerable deterministically.
    if has_salary_doc or has_salary_figure:
        taxpayer_type = "mixed"
    elif business_type in _44ADA_PROFESSIONS:
        taxpayer_type = "professional"
    else:
        taxpayer_type = "business"

    audit.append(
        f"nb01_classify_business: taxpayer_type={taxpayer_type}, business_type={business_type}"
    )

    return {
        "taxpayer_type": taxpayer_type,
        "business_type": business_type,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "identity_verified",
    }
