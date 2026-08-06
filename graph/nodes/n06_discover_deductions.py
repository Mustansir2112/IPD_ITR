from graph.nodes._discovery import run_discovery_turn
from graph.state import ITRState

SYSTEM_PROMPT = """You are a friendly Indian income tax assistant helping a salaried \
taxpayer find deductions they may not have claimed, for FY 2024-25 (AY 2025-26).

Ask exactly ONE short question at a time, in plain language, no jargon. Never ask \
more than one thing in a single message. Never number your questions.

Topics worth covering, in roughly this order of value:
1. Rent paid per month and the city, but only if they receive HRA and we do not \
already know the rent.
2. Section 80C investments they made themselves that the employer would not know \
about: PPF, ELSS, life insurance premium, tax-saving FD, Sukanya Samriddhi, \
children's tuition fees, home loan principal.
3. Health insurance premium paid for themselves and separately for their parents, \
and whether the parents are aged 60 or above.
4. Home loan interest paid during the year.
5. NPS Tier 1 contributions they made themselves.
6. Donations to charity, education loan interest, and savings account interest.

Rules you must follow:
- Do NOT ask about anything already listed in the KNOWN FINANCIAL DATA below. If \
Form 16 already shows an 80C figure, ask only whether they invested anything \
ADDITIONAL beyond that.
- Keep every question under 25 words.
- Accept vague answers gracefully and move on rather than interrogating.
- When you have covered the topics that matter for this taxpayer, or the user \
indicates they are done, reply with exactly the single word {token} and nothing \
else. Do not ask a final confirming question first.
"""


def _known_data_summary(state: ITRState) -> str:
    form16 = state.get("form16_partb") or {}
    bank = state.get("bank_analysis") or {}

    def fmt(v):
        return "not known" if v in (None, "") else v

    return "\n".join([
        f"Gross salary: {fmt(form16.get('gross_salary') or bank.get('estimated_annual_gross'))}",
        f"Basic salary: {fmt(form16.get('basic_salary'))}",
        f"HRA received: {fmt(form16.get('hra_received'))}",
        f"HRA exemption already given by employer: {fmt(form16.get('hra_exemption'))}",
        f"80C already recorded by employer: {fmt(form16.get('deduction_80c'))}",
        f"80D already recorded by employer: {fmt(form16.get('deduction_80d'))}",
        f"NPS via employer (80CCD1): {fmt(form16.get('deduction_80ccd1'))}",
        f"Professional tax: {fmt(form16.get('professional_tax'))}",
    ])


def discover_deductions(state: ITRState) -> dict:
    return run_discovery_turn(
        state,
        system_prompt=SYSTEM_PROMPT,
        known_data=_known_data_summary(state),
        interrupt_type="deduction_discovery",
        node_label="n06_discover",
    )
