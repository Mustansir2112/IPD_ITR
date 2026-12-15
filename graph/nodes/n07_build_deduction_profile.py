from tax.policies import for_state
import re
import json

from langchain_core.messages import AIMessage, HumanMessage

from agents.models import profile_reader, invoke_with_retry, response_text
from graph.state import ITRState
from tax.money import optional_amount
from tax.hra import calculate_hra_exemption, is_metro
from tax.slabs import AGE_BRACKETS

PROFILE_FIELDS = {
    "total_80c": 0.0,
    "nps_additional": 0.0,
    "rent_paid_monthly": 0.0,
    "rent_city": None,
    "rent_city_type": "non-metro",
    "health_insurance_self": 0.0,
    "health_insurance_parents": 0.0,
    "self_senior_citizen": False,
    "parents_senior_citizen": False,
    "home_loan_interest": 0.0,
    "home_loan_principal": 0.0,
    "donations_80g": 0.0,
    "education_loan_interest": 0.0,
    "savings_interest": 0.0,
    "deposit_interest": 0.0,
    # The old regime's basic exemption is 2.5L below 60, 3L at 60-79 and 5L at
    # 80+. A single senior/not-senior boolean cannot express the third case, so
    # a super senior citizen was taxed on 2.5 lakh that is exempt for them.
    "age_bracket": "below_60",
    # Section 80CCD(2): deductible in BOTH regimes, and the only Chapter VI-A
    # deduction the new regime allows. The ceiling is 14% of salary in the new
    # regime, and 10% in the old unless the employer is a government body.
    "employer_nps_contribution": 0.0,
    "government_employee": False,
}

EXTRACTION_PROMPT = """You are converting a tax deduction interview into structured data \
for {period}.

Below is the conversation between the assistant and an Indian salaried taxpayer, \
followed by the figures already known from their salary certificate.

Return ONLY a JSON object with exactly these keys and no others:

{{
  "total_80c": number,               // taxpayer's OWN eligible investments mentioned in the
                                     // conversation (PPF, ELSS, LIC, tuition fees,
                                     // tax-saving FD, home loan principal). Do NOT
                                     // include the employer-recorded investment figure.
  "nps_additional": number,          // additional voluntary pension only, exclude payroll amounts
  "rent_paid_monthly": number,       // monthly rent, 0 if they pay none
  "rent_city": string or null,       // city name exactly as the user said it
  "health_insurance_self": number,   // premium for self, spouse, children
  "health_insurance_parents": number,// premium for parents
  "self_senior_citizen": boolean,
  "parents_senior_citizen": boolean, // true if either parent is 60 or older
  "home_loan_interest": number,
  "home_loan_principal": number,
  "donations_80g": number,          // actual money donated during the year, before any deduction.
                                    // Use 0 for hypothetical amounts or a denial. Never infer eligibility.
  "education_loan_interest": number,
  "savings_interest": number,     // interest earned on savings bank accounts
  "deposit_interest": number,     // fixed/recurring deposit interest for all ages
  "age_bracket": "below_60" or "senior" or "super_senior",
                                  // "senior" is 60 to 79, "super_senior" is 80 and above
  "employer_nps_contribution": number,  // Employer pension only. Exclude all personal payments.
  "government_employee": boolean  // true only for a central or state government employer
}}

Rules:
- Use 0 for any amount the user did not mention. Never guess or infer a figure.
- age_bracket is "below_60" unless the user actually stated their age or said they
  are a senior citizen. If they said senior citizen without an age, use "senior".
- Convert words to numbers: "twenty thousand" becomes 20000, "1.5 lakh" becomes 150000.
- If the user gave an annual rent figure, divide by 12 for rent_paid_monthly.
- Output raw JSON only. No markdown fences, no commentary.

CONVERSATION:
{conversation}

KNOWN FROM THE SALARY CERTIFICATE:
{form16}
"""


def _render_conversation(messages) -> str:
    if not messages:
        return "(the taxpayer did not answer any questions)"
    lines = []
    for m in messages:
        if isinstance(m, AIMessage):
            lines.append(f"Assistant: {response_text(m)}")
        elif isinstance(m, HumanMessage):
            lines.append(f"Taxpayer: {response_text(m)}")
    return "\n".join(lines)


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


def _coerce(value, default):
    if value is None:
        return default
    if isinstance(default, bool):
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("true", "yes", "1")
    if isinstance(default, float):
        amount = optional_amount(value)
        if amount is not None and amount < 0:
            raise ValueError("Deduction amounts must be non-negative.")
        return default if amount is None else amount
    return value


def build_deduction_profile(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    form16 = state.get("form16_partb") or {}
    messages = state.get("messages") or []

    policy = for_state(state)
    prompt = EXTRACTION_PROMPT.format(
        period=policy.label + " " + policy.law,
        conversation=_render_conversation(messages),
        form16=json.dumps({
            k: form16.get(k) for k in
            ("gross_salary", "basic_salary", "hra_received", "hra_exemption",
             "deduction_80c", "deduction_80d", "deduction_80ccd1",
             "employer_nps_contribution", "professional_tax")
        }, indent=2),
    )

    raw = {}
    replies = [response_text(m).lower().strip().rstrip(".!") for m in messages if isinstance(m, HumanMessage)]
    if replies and all(answer in {"done", "i am done", "none", "no", "0"} for answer in replies):
        raw = {"total_80c": 0}
    elif state.get("demo_mode"):
        answer = next((response_text(m) for m in messages if isinstance(m, HumanMessage)), "0")
        raw = {"education_loan_interest": optional_amount(answer)}
    else:
        try:
            raw = _parse_json_object(response_text(invoke_with_retry(profile_reader, prompt)))
            if not raw:
                audit.append("n07_build_profile: LLM returned no parsable JSON, using defaults")
        except Exception as e:
            errors.append(f"Could not parse the deduction conversation: {e}")
            audit.append(f"n07_build_profile: LLM call failed ({type(e).__name__}), using defaults")

    flags = list(state.get("validation_flags") or [])
    if not raw and messages:
        flags.append({"field": "deduction_profile", "severity": "error",
                      "issue": "The deduction interview could not be interpreted."})
    profile = {k: _coerce(raw.get(k), default) for k, default in PROFILE_FIELDS.items()}

    # Only extract numeric facts the taxpayer supplied. Suggestions or assistant
    # messages cannot supply evidence for an automatic deduction.
    if messages and not state.get("demo_mode"):
        supplied = {float(value.replace(",", "")) for m in messages if isinstance(m, HumanMessage)
                    for value in re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", response_text(m))}
        for key, amount in profile.items():
            if type(amount) is not float or not amount or amount in supplied:
                continue
            if key == "employer_nps_contribution" and form16.get(key) == amount:
                continue
            flags.append({"field": key, "severity": "error",
                          "issue": "Confirm the actual amount in digits. A suggested or ambiguous amount cannot be used."})
            profile[key] = 0.
    additional = _coerce(form16.get("additional_nps"), 0.)
    if additional:
        if profile["nps_additional"] not in (0., additional):
            flags.append({"field": "additional_nps", "severity": "error",
                          "issue": "Confirm the separate voluntary NPS payment."})
        profile["nps_additional"] = additional

    # The interview may repeat the annual figure already stated on Form 16.
    # Reconcile a single employer contribution before applying each regime's cap.
    documented_nps = _coerce(form16.get("employer_nps_contribution"), 0.0)
    if documented_nps:
        if profile["employer_nps_contribution"] not in (0, documented_nps):
            flags.append({"field": "employer_nps_contribution", "severity": "error",
                          "issue": "The employer NPS amount differs from Form 16. Verify the employer contribution."})
        profile["employer_nps_contribution"] = documented_nps

    # age_bracket picks the old regime's basic exemption, so an unrecognised
    # value must not reach the tax engine. It and self_senior_citizen are two
    # views of one fact and the model can return them disagreeing, so they are
    # reconciled here: whichever says "older" wins, since a taxpayer only ever
    # mentions their age at all when it earns them something.
    bracket = str(profile.get("age_bracket") or "").strip().lower()
    if bracket not in AGE_BRACKETS:
        bracket = "below_60"
    if profile.get("self_senior_citizen") and bracket == "below_60":
        bracket = "senior"
    if bracket in ("senior", "super_senior"):
        profile["self_senior_citizen"] = True
    bracket = state.get("age_group") or bracket
    profile["age_bracket"] = bracket
    profile["self_senior_citizen"] = state.get("resident", True) and bracket != "below_60"

    raw_city = profile.get("rent_city")
    rent_city = raw_city if isinstance(raw_city, str) else None
    profile["rent_city"] = rent_city
    profile["rent_city_type"] = "metro" if is_metro(rent_city, policy) else "non-metro"

    # The employer's own investment figure from Form 16 has to be added to what the
    # taxpayer reported separately, otherwise EPF already on the payslip would
    # be silently dropped from the claim.
    employer_80c = _coerce(form16.get("deduction_80c"), 0.0)
    profile["employer_80c"] = employer_80c
    if profile["total_80c"] and profile["total_80c"] == employer_80c:
        flags.append({"field": "investments", "severity": "warning",
                      "issue": "The payroll investment and interview amount match. Counted once."})
        profile["total_80c"] = 0.
    profile["total_80c"] = round(profile["total_80c"] + employer_80c, 2)

    employer_80d = _coerce(form16.get("deduction_80d"), 0.0)
    if employer_80d and profile["health_insurance_self"] not in (0, employer_80d):
        flags.append({"field": "health_insurance", "severity": "error",
                      "issue": "Reconcile the interview premium with the employer's health premium."})
    if employer_80d and not profile["health_insurance_self"]:
        profile["health_insurance_self"] = employer_80d

    # HRA exemption is arithmetic, so it is computed in pure Python from the
    # profile rather than asked of any model.
    basic = _coerce(form16.get("basic_salary"), 0.0)
    hra_received = _coerce(form16.get("hra_received"), 0.0)
    profile["hra_exemption_calculated"] = calculate_hra_exemption(
        basic_annual=basic + _coerce(form16.get("qualifying_da"), 0.),
        hra_received_annual=hra_received,
        rent_paid_annual=profile["rent_paid_monthly"] * 12,
        city_type=profile["rent_city_type"],
    )

    audit.append("n07_build_profile: merged document and interview deductions")

    return {
        "deduction_profile": profile,
        "validation_flags": flags,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "deductions_discovered",
    }
