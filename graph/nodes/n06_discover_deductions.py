from graph.nodes._discovery import run_discovery_turn
from graph.state import ITRState

SYSTEM_PROMPT = """Collect facts for an individual. Ask one brief question at a time.
Ask about actual additional investments beyond payroll, health premiums, education interest,
eligible self-occupied loan interest, donations, rent and city, savings and deposit interest.
Separate employee, additional voluntary and employer pension amounts. Ask for annual rupees
and monthly rent. Never recommend claims, quote a limit, compute tax or decide eligibility.
Do not repeat known facts. End with {token} when the user says done."""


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
        f"Investments already recorded by employer: {fmt(form16.get('deduction_80c'))}",
        f"Health premium already recorded by employer: {fmt(form16.get('deduction_80d'))}",
        f"Employee NPS: {fmt(form16.get('deduction_80ccd1'))}",
        f"Employer NPS: {fmt(form16.get('employer_nps_contribution'))}",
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
