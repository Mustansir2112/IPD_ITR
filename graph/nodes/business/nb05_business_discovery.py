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
    presumptive = bool(state.get("presumptive_opt_in"))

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
        lines.append(f"Investments already recorded by employer: {fmt(form16.get('deduction_80c'))}")
    return "\n".join(lines)


def business_discovery(state: ITRState) -> dict:
    return run_discovery_turn(
        state,
        system_prompt=SYSTEM_PROMPT,
        known_data=_known_data_summary(state),
        interrupt_type="deduction_discovery",
        node_label="nb05_business_discovery",
    )
