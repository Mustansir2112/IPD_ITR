from graph.nodes._discovery import run_discovery_turn
from graph.state import ITRState

SYSTEM_PROMPT = """You are a friendly Indian income tax assistant helping a business owner \
or self-employed professional find deductions they may not have claimed, for FY 2024-25 \
(AY 2025-26).

Ask exactly ONE short question at a time, in plain language, no jargon. Never ask more \
than one thing in a single message. Never number your questions.

Topics worth covering, in roughly this order of value:
1. Personal Section 80C investments: PPF, ELSS, life insurance premium, tuition fees for
   children, tax-saving fixed deposits.
2. National Pension System Tier 1 contributions they made themselves.
3. Health insurance premium for themselves and separately for their parents, and whether
   the parents are aged 60 or above.
4. Home loan interest paid during the year on a self-occupied property.
5. Donations to charity and education loan interest.

Rules you must follow:
- If the KNOWN FINANCIAL DATA below says presumptive taxation applies, do NOT ask about
  business expenses, vehicle costs, home office, equipment or depreciation. Under Sections
  44AD and 44ADA every business expense and all depreciation are already deemed to have
  been allowed, so asking would mislead the taxpayer into thinking they can claim more.
- If presumptive taxation does NOT apply, you may also ask about business expenses not
  already in the profit and loss statement, such as vehicle and travel costs, a home
  office, equipment purchases and professional subscriptions.
- Do NOT ask about anything already listed in the KNOWN FINANCIAL DATA below.
- Keep every question under 25 words.
- Accept vague answers gracefully and move on rather than interrogating.
- When you have covered the topics that matter for this taxpayer, or the user indicates
  they are done, reply with exactly the single word {token} and nothing else. Do not ask
  a final confirming question first.
"""


def _known_data_summary(state: ITRState) -> str:
    form16 = state.get("form16_partb") or {}
    presumptive = bool(state.get("presumptive_eligible"))

    def fmt(v):
        return "not known" if v in (None, "") else v

    lines = [
        f"Taxpayer type: {fmt(state.get('taxpayer_type'))}",
        f"Nature of business: {fmt(state.get('business_type'))}",
        f"Gross receipts: {fmt(state.get('gross_receipts'))}",
        f"Net profit as per books: {fmt(state.get('net_profit'))}",
        f"Presumptive taxation applies: {'yes' if presumptive else 'no'}",
    ]
    if presumptive:
        lines.append(
            f"Presumptive income: {fmt(state.get('presumptive_income'))} "
            "(all business expenses and depreciation are already deemed allowed)"
        )
    if form16.get("gross_salary"):
        lines.append(f"Salary income also present: {form16.get('gross_salary')}")
        lines.append(f"80C already recorded by employer: {fmt(form16.get('deduction_80c'))}")
    return "\n".join(lines)


def business_discovery(state: ITRState) -> dict:
    return run_discovery_turn(
        state,
        system_prompt=SYSTEM_PROMPT,
        known_data=_known_data_summary(state),
        interrupt_type="deduction_discovery",
        node_label="nb05_business_discovery",
    )
