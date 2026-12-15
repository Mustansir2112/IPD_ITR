"""Period and provenance checks independent of extraction provider."""
import re

from tax.money import optional_amount
from tax.policies import Policy

_YEAR = re.compile(
    r"\b(assessment\s+year|financial\s+year|tax\s+year|[aft]\.?\s*y\.?)\s*[:.-]?\s*"
    r"(20\d\d)\s*[-–—/]\s*(\d{4}|\d{2})\b", re.I)
_FORM = re.compile(r"\bform\s*(?:no\.?\s*)?(130|131|168|16A|26AS|16)\b", re.I)
ALIASES = {
    "gross_salary": ("gross salary", "total gross salary", "gross salary before deductions"),
    "basic_salary": ("basic salary", "basic pay"),
    "qualifying_da": ("qualifying dearness allowance",),
    "net_taxable_salary": ("taxable salary", "income chargeable under the head salaries"),
    "hra_received": ("house rent allowance received", "hra received"),
    "professional_tax": ("professional tax", "tax on employment"),
    "tds_as_per_form16": ("total tax deducted at source", "total tds", "tds deducted"),
    "deduction_80c": ("eligible investments", "deduction under section 80c"),
    "employer_nps_contribution": ("employer nps contribution", "employer contribution to nps"),
    "deduction_80ccd1": ("employee nps contribution",),
    "additional_nps": ("additional voluntary nps",),
    "amount_paid": ("total amount paid", "amount credited"),
    "total_tds_salary": ("tds on salary", "salary tds", "total tds on salary"),
    "total_tds_non_salary": ("other tds", "non-salary tds"),
    "total_tcs": ("total tcs", "tax collected at source"),
    "advance_tax_paid": ("advance tax paid", "advance tax"),
    "self_assessment_tax_paid": ("self assessment tax paid", "self-assessment tax"),
}
REFS = {"employer_nps_contribution": "employer_nps", "deduction_80ccd1": "employee_nps",
        "deduction_80c": "investments", "deduction_80d": "health_insurance", "hra_exemption": "hra",
        "lta_exemption": "lta", "professional_tax": "professional_tax", "standard_deduction": "standard_deduction",
        "additional_nps": "additional_nps"}


def document_type(text: str) -> str | None:
    form = _FORM.search(text[:550])
    if form:
        number = form[1].upper()
        if number in ("16A", "131"):
            return "non_salary_tds"
        if number in ("26AS", "168"):
            return "form26as"
        if re.search(r"gross salary|part\s*[-:]?\s*[BC]\b|annexure[- ]I\b", text, re.I):
            return "form16_partb"
        return "form16_parta"
    if re.search(r"annual information statement|taxpayer information summary|\bAIS\b|\bTIS\b", text[:180], re.I):
        return "form26as"
    if re.search(r"rent receipt|investment proof|NPS (?:contribution )?certificate|home loan (?:interest )?certificate",
                 text[:180], re.I):
        return "supporting_proof"
    return None


def verify_period(text: str, policy: Policy, fields: dict | None = None) -> None:
    printed = {}
    for label, start, end in _YEAR.findall(text):
        expected = policy.assessment if label.lower().startswith("a") else policy.year
        field = {"a": "assessment_year", "f": "financial_year", "t": "tax_year"}[label[0].lower()]
        printed[field] = f"{start}-{end[-2:]}"
        if (not expected or f"{start}-{end[-2:]}" != expected
                or len(end) == 4 and int(end) != int(start) + 1
                or label.lower().startswith("t") and policy.assessment):
            raise ValueError(f"Document period {label} {start}-{end} conflicts with {policy.label}.")
    for form in _FORM.findall(text[:550]):
        if form.upper() not in policy.forms:
            raise ValueError(f"Form {form} conflicts with {policy.label}. Check the document year.")
    if fields is not None:
        # A provider can transpose the adjacent FY and AY. Validate every
        # printed year first and use the exact labelled values as evidence.
        if printed:
            for key in ("assessment_year", "financial_year", "tax_year"):
                fields.pop(key, None)
            fields.update(printed)
            return
        for key, title in (("financial_year", "FY"), ("assessment_year", "AY"), ("tax_year", "TY")):
            year = fields.get(key)
            if year:
                token = f"{title} {year}"
                if not _YEAR.fullmatch(token):
                    raise ValueError("Unable to verify the extracted document year.")
                verify_period(token, policy)
                fields[key] = policy.assessment if title == "AY" else policy.year


def labelled_fields(text: str, keys) -> tuple[dict, dict]:
    """Exact, single-valued native rows only. Never reconstruct gross from net."""
    values, sources = {}, {}
    for i, page in enumerate(text.split("\f"), 1):
        for line in page.splitlines():
            for key in keys:
                for alias in ALIASES.get(key, ()):
                    match = re.fullmatch(r"\s*(" + re.escape(alias) +
                                         r")\s*[:|]\s*(?:Rs\.?|INR|₹)?\s*([-+\d.,]+)\s*", line, re.I)
                    if match:
                        value = optional_amount(match[2])
                        if key in values and values[key] != value:
                            raise ValueError(f"Conflicting values for {alias}.")
                        values[key], sources[key] = value, (match[1], i)
        pan = re.search(r"\b(?:employee |taxpayer |deductee )?PAN\s*[:|]\s*([A-Z]{5}\d{4}[A-Z])\b", page, re.I)
        if pan:
            for key in ("employee_pan", "pan"):
                if key in keys:
                    values[key], sources[key] = pan[1].upper(), ("PAN", i)
    return values, sources


def evidence(doc: dict, raw: dict, sources: dict, policy: Policy, confidence: float) -> list[dict]:
    rows = []
    for key, value in raw.items():
        if value is None or value == "":
            continue
        name, page = sources.get(key, (None, None))
        if key in ("financial_year", "assessment_year", "tax_year"):
            for n, content in enumerate(doc["raw_text"].split("\f"), 1):
                for label, start, end in _YEAR.findall(content):
                    if f"{start}-{end[-2:]}" == value and label[0].lower() == key[0]:
                        name, page = label, n
        if page is None:
            pages = [n for n, text in enumerate(doc["raw_text"].split("\f"), 1)
                     if str(value).removesuffix(".0") in text.replace(",", "")]
            page = pages[0] if len(pages) == 1 else None
        rows.append(dict(source=doc["filename"], field=key, original_field=name,
                         value=value, page=page, confidence=confidence, tax_period=policy.key,
                         statutory_reference=policy.sections.get(REFS.get(key, key)),
                         method="label" if name else "provider"))
    return rows


def combine_employers(first: dict, second: dict) -> dict:
    """Only disjoint gross certificates for one PAN can be summed."""
    pan = first.get("employee_pan")
    employers = set(first.get("employers") or [first.get("employer_tan")])
    tan = second.get("employer_tan")
    if (not pan or pan != second.get("employee_pan") or not tan or None in employers or tan in employers
            or not first.get("gross_salary") or not second.get("gross_salary")):
        raise ValueError("Duplicate or ambiguous salary certificates. Verify PAN, employer TAN and gross salary.")
    if any(d.get(key) for d in (first, second) for key in
           ("previous_employer_salary", "employer_nps_contribution", "hra_received", "lta_exemption",
            "deduction_80c", "deduction_80d", "deduction_80ccd1", "additional_nps", "annuity")):
        raise ValueError("Multiple employers with overlapping deductions or allowances require manual review.")
    result: dict = dict(first, employers=sorted(employers | {tan}))
    for key in ("gross_salary", "basic_salary", "professional_tax", "tds_as_per_form16", "qualifying_da"):
        result[key] = sum(optional_amount(d.get(key)) or 0 for d in (first, second))
    return result
