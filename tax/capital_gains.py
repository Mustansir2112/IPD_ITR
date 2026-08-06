# Capital gains rates per Finance (No. 2) Act, 2024 (applicable from
# 23 July 2024, taken as the FY 2024-25 default since transaction-level
# dates aren't captured in state -- see capital_gains extraction template).
EQUITY_STCG_RATE = 0.20          # Section 111A
EQUITY_LTCG_RATE = 0.125         # Section 112A
EQUITY_LTCG_EXEMPTION = 1_25_000
PROPERTY_LTCG_RATE = 0.125       # Section 112, without indexation


def compute_equity_stcg_tax(stcg_amount: float) -> float:
    return max(0.0, stcg_amount or 0.0) * EQUITY_STCG_RATE


def compute_equity_ltcg_tax(ltcg_amount: float) -> float:
    taxable = max(0.0, (ltcg_amount or 0.0) - EQUITY_LTCG_EXEMPTION)
    return taxable * EQUITY_LTCG_RATE


def compute_property_ltcg_tax(ltcg_amount: float) -> float:
    return max(0.0, ltcg_amount or 0.0) * PROPERTY_LTCG_RATE


def compute_total_capital_gains_tax(capital_gains: dict) -> dict:
    capital_gains = capital_gains or {}

    equity_stcg_tax = compute_equity_stcg_tax(capital_gains.get("equity_stcg", 0.0))
    equity_ltcg_tax = compute_equity_ltcg_tax(capital_gains.get("equity_ltcg", 0.0))
    property_ltcg_tax = compute_property_ltcg_tax(capital_gains.get("property_ltcg", 0.0))

    return {
        "equity_stcg_tax": equity_stcg_tax,
        "equity_ltcg_tax": equity_ltcg_tax,
        "property_ltcg_tax": property_ltcg_tax,
        "total_capital_gains_tax": equity_stcg_tax + equity_ltcg_tax + property_ltcg_tax,
    }
