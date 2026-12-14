import json
from pathlib import Path

from agents.models import groq_large, invoke_with_retry, response_text
from graph.state import ITRState
from tax.deductions import (
    CESS_RATE,
    MAX_80C,
    MAX_80CCD_1B,
    MAX_80D_PARENTS,
    MAX_80D_PARENTS_SENIOR,
    MAX_80D_SELF_FAMILY,
    MAX_80D_SELF_FAMILY_SENIOR,
    MAX_SECTION_24,
    REBATE_87A_OLD_INCOME_LIMIT,
)
from tax.slabs import get_marginal_rate_old

TAX_RULES_DIR = Path(__file__).parent.parent.parent / "tax_rules"


# Groq rejects an oversized request outright with a 413 rather than truncating.
# The full rule set is ~55k characters, and on the business track (which also
# loads business_rules.txt) that reliably exceeded the limit and killed every
# description. The model only needs instrument names for the sections in the
# gap list, so a bounded excerpt is sufficient.
MAX_RULES_CHARS = 18_000


# Which phrases in the rule text correspond to each gap this node can raise.
# Only the paragraphs matching the taxpayer's actual gaps are sent.
_SECTION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "80C": ("80C", "80CCE"),
    "80CCD(1B)": ("80CCD", "National Pension"),
    "80D-self": ("80D", "health insurance"),
    "80D-parents": ("80D", "health insurance", "parents"),
    "24(b)": ("Section 24", "home loan", "housing loan"),
    "87A-cliff": ("87A", "rebate"),
}


def _load_rules(taxpayer_type, gaps: list[dict]) -> tuple[str, list[str]]:
    """Selects only the rule paragraphs relevant to the gaps actually found.

    Sending all four rule files cost roughly 4,500 tokens on every call
    regardless of the taxpayer, which is the single largest consumer of the
    Groq daily token allowance -- enough to exhaust a free tier in about five
    filings. A taxpayer with two unused deductions needs the paragraphs for
    those two sections, not the whole corpus.
    """
    sections = {gap.get("section", "") for gap in gaps}

    files = ["deduction_rules.txt"]
    if taxpayer_type in ("business", "professional", "mixed"):
        files.append("business_rules.txt")
    # The 87A rebate is described in the regime files, not the deduction file,
    # so trimming to deduction_rules alone left the cliff opportunity with no
    # supporting text at all while still claiming the files had been loaded.
    if "87A-cliff" in sections:
        files.append("old_regime_rules.txt")

    present = [f for f in files if (TAX_RULES_DIR / f).exists()]
    if not present:
        return "", []

    keywords: set[str] = set()
    for section in sections:
        keywords.update(_SECTION_KEYWORDS.get(section, ()))

    paragraphs: list[str] = []
    used: list[str] = []
    for name in present:
        matched = False
        for para in (TAX_RULES_DIR / name).read_text(encoding="utf-8").split("\n\n"):
            para = para.strip()
            if not para:
                continue
            # With no gaps there is nothing to describe, so nothing is sent.
            if keywords and any(k.lower() in para.lower() for k in keywords):
                paragraphs.append(para)
                matched = True
        # Only report a file as used if a paragraph from it actually survived
        # the filter, so rag_context_used stays truthful.
        if matched:
            used.append(name)

    return "\n\n".join(paragraphs), used


def _bounded_rules(context: str) -> str:
    if len(context) <= MAX_RULES_CHARS:
        return context
    # Cut at a paragraph boundary so the model never sees half a sentence.
    clipped = context[:MAX_RULES_CHARS]
    boundary = clipped.rfind("\n\n")
    return clipped[:boundary] if boundary > 0 else clipped


def _to_number(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _compute_gaps(state: ITRState) -> list[dict]:
    """All gap arithmetic happens here in pure Python. The LLM never computes
    a number -- it only describes the gaps this function found."""
    profile = state.get("deduction_profile") or {}
    old_regime = state.get("old_regime") or {}
    taxable = _to_number(old_regime.get("taxable_income"))

    # The marginal rate depends on the basic exemption, which depends on age:
    # a super senior citizen's first 5 lakh is exempt, so the rate a deduction
    # actually saves them differs from a younger taxpayer's on the same income.
    marginal = get_marginal_rate_old(taxable, profile.get("age_bracket"))
    saving_factor = marginal * (1 + CESS_RATE)

    self_cap = (
        MAX_80D_SELF_FAMILY_SENIOR if profile.get("self_senior_citizen")
        else MAX_80D_SELF_FAMILY
    )
    parents_cap = (
        MAX_80D_PARENTS_SENIOR if profile.get("parents_senior_citizen")
        else MAX_80D_PARENTS
    )

    candidates = [
        ("80C", "Section 80C investments",
         _to_number(profile.get("total_80c")), MAX_80C),
        ("80CCD(1B)", "Additional NPS contribution",
         _to_number(profile.get("nps_additional")), MAX_80CCD_1B),
        ("80D-self", "Health insurance for self and family",
         _to_number(profile.get("health_insurance_self")), self_cap),
        ("80D-parents", "Health insurance for parents",
         _to_number(profile.get("health_insurance_parents")), parents_cap),
        ("24(b)", "Home loan interest",
         _to_number(profile.get("home_loan_interest")), MAX_SECTION_24),
    ]

    gaps = []
    for section, label, claimed, cap in candidates:
        gap = max(0.0, cap - claimed)
        if gap <= 0:
            continue
        # Section 24(b) only helps someone who actually has a home loan;
        # suggesting they take one to save tax would be absurd advice.
        if section == "24(b)" and claimed <= 0:
            continue
        gaps.append({
            "section": section,
            "label": label,
            "current_claimed": claimed,
            "maximum_allowed": float(cap),
            "gap": gap,
            "additional_tax_saved": round(gap * saving_factor, 2),
            "marginal_rate": marginal,
        })

    gaps.sort(key=lambda g: g["additional_tax_saved"], reverse=True)
    return gaps


def _rebate_cliff_opportunity(state: ITRState) -> dict | None:
    """The Section 87A rebate is a cliff, not a taper: taxable income of
    5,00,000 pays nothing while 5,15,000 pays full tax on everything above
    2,50,000. A taxpayer sitting just over the edge can wipe out their entire
    bill with a small extra deduction, which is usually the single most
    valuable thing we can tell them."""
    old_regime = state.get("old_regime") or {}
    taxable = _to_number(old_regime.get("taxable_income"))
    liability = _to_number(old_regime.get("total_tax_liability"))

    if not (REBATE_87A_OLD_INCOME_LIMIT < taxable <= REBATE_87A_OLD_INCOME_LIMIT + 50_000):
        return None
    if liability <= 0:
        return None

    needed = taxable - REBATE_87A_OLD_INCOME_LIMIT
    return {
        "section": "87A-cliff",
        "label": "Section 87A rebate threshold",
        "current_claimed": 0.0,
        "maximum_allowed": float(REBATE_87A_OLD_INCOME_LIMIT),
        "gap": needed,
        "additional_tax_saved": round(liability, 2),
        "marginal_rate": get_marginal_rate_old(
            taxable, (state.get("deduction_profile") or {}).get("age_bracket")
        ),
    }


DESCRIPTION_PROMPT = """You are an Indian tax advisor writing short, practical notes for a \
salaried taxpayer filing for FY 2024-25 under the OLD regime.

Use only the tax rules provided below as your source of truth. Do not invent limits, \
rates or instruments that do not appear there.

TAX RULES:
{rules}

The following deduction gaps have ALREADY been calculated for this taxpayer. The \
numbers are correct -- never recalculate or contradict them:

{gaps}

For each gap, return one object in a JSON array with exactly these keys:
  "section"               - copy the value of the "section" field exactly, with no
                            added prefix and no change of case
  "description"           - one or two sentences, under 40 words, addressed to the
                            taxpayer as "you". State the AMOUNT_THEY_CAN_STILL_INVEST
                            and the TAX_THIS_SAVES figures exactly as given. Never
                            write a sentence like "claim Rs 0" -- the only amount worth
                            mentioning is what they can still invest.
  "suggested_instruments" - array of 2 to 4 specific instrument names appropriate to
                            that section, drawn from the tax rules above

For the section "87A-cliff", explain that investing the stated amount brings their \
taxable income down to Rs 5,00,000, which triggers the Section 87A rebate and removes \
their entire tax bill rather than merely reducing it.

Return ONLY the raw JSON array. No markdown fences, no commentary.
"""


def _normalise_section(value) -> str:
    """Models tend to echo the identifier back with a stray 'section' prefix or
    different casing. Normalise both sides before matching."""
    text = str(value).strip().lower()
    if text.startswith("section "):
        text = text[len("section "):]
    return text.strip()


def _parse_json_array(raw: str) -> list:
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:]
    start = text.find("[")
    if start == -1:
        return []
    try:
        parsed, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else []


def optimize_taxes(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])

    gaps = _compute_gaps(state)
    cliff = _rebate_cliff_opportunity(state)
    if cliff:
        gaps.insert(0, cliff)

    rules_context, files_loaded = _load_rules(state.get("taxpayer_type"), gaps)

    if not gaps:
        audit.append("n10_optimize: no unused deduction capacity found")
        return {
            "optimization_suggestions": [],
            "rag_context_used": ", ".join(files_loaded),
            "audit_trail": audit,
            "current_phase": "optimization_done",
        }

    # Two things this format fixes. The section id is a labelled field rather
    # than inline prose, because "- section 80C (...)" made the model echo back
    # "section 80C" as the identifier and nothing matched on lookup. And only
    # the two figures the sentence actually needs are given -- including the
    # already-claimed amount led to descriptions like "Claim Rs 0 of Rs 50,000".
    gap_summary = "\n".join(
        f'{{"section": "{g["section"]}"}} | topic: {g["label"]}'
        f' | AMOUNT_THEY_CAN_STILL_INVEST: Rs {g["gap"]:,.0f}'
        f' | TAX_THIS_SAVES: Rs {g["additional_tax_saved"]:,.0f}'
        for g in gaps
    )

    descriptions: dict[str, dict] = {}
    if not state.get("demo_mode") and groq_large is not None:
        try:
            raw = response_text(invoke_with_retry(
                groq_large,
                DESCRIPTION_PROMPT.format(rules=_bounded_rules(rules_context), gaps=gap_summary),
            ))
            for item in _parse_json_array(raw):
                if isinstance(item, dict) and item.get("section"):
                    descriptions[_normalise_section(item["section"])] = item
        except Exception as e:
            errors.append(f"Could not generate optimization descriptions: {e}")
            audit.append(f"n10_optimize: description LLM call failed ({type(e).__name__})")

    suggestions: list[dict] = []
    for g in gaps:
        described = descriptions.get(_normalise_section(g["section"]), {})
        instruments = described.get("suggested_instruments")
        suggestions.append({
            "section": g["section"],
            "label": g["label"],
            "current_claimed": g["current_claimed"],
            "maximum_allowed": g["maximum_allowed"],
            "gap": g["gap"],
            "additional_tax_saved": g["additional_tax_saved"],
            "description": described.get("description")
                or f"For future planning, the unused capacity was Rs {g['gap']:,.0f} under {g['section']}, "
                   f"saving about Rs {g['additional_tax_saved']:,.0f} in tax.",
            "suggested_instruments": instruments if isinstance(instruments, list) else [],
        })

    audit.append(
        "n10_optimize: {} suggestion(s), potential saving Rs {:,.0f}, rules from {}".format(
            len(suggestions),
            sum(s["additional_tax_saved"] for s in suggestions),
            ", ".join(files_loaded),
        )
    )

    return {
        "optimization_suggestions": suggestions,
        "rag_context_used": ", ".join(files_loaded),
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "optimization_done",
    }
