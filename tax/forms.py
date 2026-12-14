"""Candidate form for the supported resident-individual income heads."""
from tax.capital_gains import EQUITY_LTCG_EXEMPTION, normalise_capital_gains

SIMPLE_FORM_INCOME_LIMIT = 50_00_000


def candidate_form(total_income, capital_gains, *, business=False, presumptive=False):
    gains = normalise_capital_gains(capital_gains or {})
    split = [gains.get("equity_ltcg_before_23jul", 0), gains.get("equity_ltcg_from_23jul", 0)]
    equity_ltcg = sum(split) if any(split) else gains.get("equity_ltcg", 0)
    other_gain = any(value for key, value in gains.items()
                     if key.startswith(("equity_stcg", "property_stcg", "property_ltcg", "debt_stcg", "debt_ltcg")))
    unknown_gain = (gains.get("total_short_term_gains", 0) != 0 or
                    gains.get("total_long_term_gains", 0) not in (0, equity_ltcg))
    simple = (total_income <= SIMPLE_FORM_INCOME_LIMIT and not other_gain and not unknown_gain
              and all(value >= 0 for value in split) and 0 <= equity_ltcg <= EQUITY_LTCG_EXEMPTION)
    if business:
        return "ITR-4" if simple and presumptive else "ITR-3"
    return "ITR-1" if simple else "ITR-2"
