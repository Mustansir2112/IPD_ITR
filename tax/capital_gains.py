"""Capital gains for FY 2024-25, which is split in two by the Finance (No. 2)
Act, 2024.

Transfers up to 22 July 2024 are taxed at the old rates and transfers from
23 July 2024 at the new ones, so a single financial year carries two rate sets:

                              up to 22 Jul 2024      from 23 Jul 2024
    Listed equity STCG  111A          15%                   20%
    Listed equity LTCG  112A          10%                 12.5%
    Other LTCG          112     20% with indexation  12.5% without indexation

Three things make this more than a pair of rate tables:

1. The section 112A exemption is ONE annual threshold of Rs 1,25,000 for the
   whole year, not Rs 1,25,000 per period. Computing the two halves
   independently would hand out the allowance twice.

2. Where gains straddle the date, that single allowance is set against the
   12.5% half first, because relieving the higher-taxed gain leaves the
   taxpayer better off and nothing in the section dictates an order.

3. Land or buildings acquired before 23 July 2024 and sold on or after it keep
   a grandfathered option for a RESIDENT individual or HUF: the tax is the
   lower of 12.5% without indexation and 20% with it. That needs both the
   indexed and the unindexed gain, so both are accepted.

The engine previously applied post-July rates to the whole year. For someone
who sold listed equity in, say, May 2024 that over-charged them by a third on
short-term gains -- 20% where 15% was due.
"""

from calendar import monthrange
from datetime import date
from tax.money import optional_amount
from tax.policies import LEGACY, Policy

# The date the amended rates take effect. Transfers ON this date use the new
# rates; the day before uses the old ones.
REGIME_CHANGE_DATE = date(2024, 7, 23)

EQUITY_STCG_RATE_BEFORE = 0.15          # Section 111A
EQUITY_STCG_RATE_FROM = 0.20

EQUITY_LTCG_RATE_BEFORE = 0.10          # Section 112A
EQUITY_LTCG_RATE_FROM = 0.125

OTHER_LTCG_RATE_BEFORE = 0.20           # Section 112, with indexation
OTHER_LTCG_RATE_FROM = 0.125            # Section 112, without indexation
OTHER_LTCG_RATE_INDEXED = 0.20          # the grandfathered alternative

# Section 112A threshold, raised from 1,00,000 and applying to the whole of
# FY 2024-25 per the CBDT's own clarification -- not only to gains from 23 July.
EQUITY_LTCG_EXEMPTION = 1_25_000


def slab_taxed_gains(capital_gains: dict) -> float:
    """Gains that are charged at ordinary slab rates rather than a special one.

    Short-term gains on anything outside section 111A -- immovable property,
    debt funds, gold, unlisted shares -- are simply part of total income. So
    are gains on a specified mutual fund under section 50AA, which deems them
    short-term however long the units were held; a broker reports those as
    debt STCG, so they arrive here.

    All three were being extracted and then read by nothing at all, so the
    income vanished from the return entirely. Unlike 111A/112A gains these
    DO attract Chapter VI-A deductions and ordinary surcharge, which is why
    they join gross total income rather than the special-rate pot.
    """
    gains = capital_gains or {}
    return max(0.0, _num(gains.get("debt_stcg"))) + max(
        0.0, _num(gains.get("property_stcg"))
    )


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return 0.0
    return 0.0


def _split(gains: dict, base: str) -> tuple[float, float]:
    """Reads a gain that may be stated split by period or as a single figure.

    A broker's FY 2024-25 tax P&L usually splits at 23 July already, because
    the rate change forced them to. When only a combined figure is available
    it is treated as falling on or after 23 July: that is the higher rate for
    every category, so an unknown date over-states tax rather than under-states
    it, and the taxpayer is told the assumption was made.
    """
    before = _num(gains.get(f"{base}_before_23jul"))
    on_or_after = _num(gains.get(f"{base}_from_23jul"))
    if before or on_or_after:
        return max(0.0, before), max(0.0, on_or_after)
    return 0.0, max(0.0, _num(gains.get(base)))


def date_is_before_change(transfer_date) -> bool:
    """True when a transfer falls under the pre-amendment rates."""
    if isinstance(transfer_date, str):
        try:
            transfer_date = date.fromisoformat(transfer_date.strip()[:10])
        except ValueError:
            return False
    if not isinstance(transfer_date, date):
        return False
    return transfer_date < REGIME_CHANGE_DATE


# Bookkeeping the confidence scorer adds, and the date fields, none of which
# are amounts. Coercing them with a numeric helper turned a date into 0.0 and
# a confidence score into a capital gain.
_NON_AMOUNT_KEYS = {
    "financial_year", "assessment_year", "tax_year",
    "extraction_confidence", "field_flags", "plausibility_issues",
    "property_acquisition_date", "property_sale_date",
    "property_acquired_before_23jul", "equity_acquisition_date", "equity_sale_date",
}


def normalise_capital_gains(raw: dict) -> dict:
    """Turns a raw extraction into the shape the tax engine expects.

    Amounts are coerced to numbers, scorer bookkeeping is dropped, and whether
    the property predates 23 July 2024 is derived from its acquisition date --
    that single fact decides whether the grandfathered indexation option is
    available at all, and no amount field carries it.
    """
    raw = raw or {}
    cleaned = {
        key: optional_amount(value) or 0.
        for key, value in raw.items()
        if key not in _NON_AMOUNT_KEYS and value not in (None, "")
    }

    acquisition = raw.get("property_acquisition_date")
    if acquisition:
        cleaned["property_acquired_before_23jul"] = date.fromisoformat(str(acquisition)) < REGIME_CHANGE_DATE
    elif "property_acquired_before_23jul" in raw:
        cleaned["property_acquired_before_23jul"] = bool(
            raw["property_acquired_before_23jul"]
        )

    return cleaned


def compute_total_capital_gains_tax(
    capital_gains: dict,
    basic_exemption_available: float = 0.0,
    resident_individual: bool = True,
    policy: Policy = LEGACY,
) -> dict:
    """Tax on capital gains, and the gains themselves for the surcharge base.

    basic_exemption_available is the part of the taxpayer's basic exemption
    their ordinary income did not use up. A resident may set that shortfall
    against gains under 111A and 112A, and it is applied here -- to the
    highest-taxed gain first -- rather than by the caller, so the rate ordering
    lives next to the rates it depends on.
    """
    gains = capital_gains or {}
    check_gains(gains, policy, resident_individual)

    stcg_before, stcg_from = _split(gains, "equity_stcg")
    ltcg_before, ltcg_from = _split(gains, "equity_ltcg")
    prop_before, prop_from = _split(gains, "property_ltcg")
    debt_ltcg_before, debt_ltcg_from = _split(gains, "debt_ltcg")

    # The indexed figure for a property sold on or after 23 July, where the
    # taxpayer also has the pre-amendment computation available.
    prop_from_indexed = _num(gains.get("property_ltcg_from_23jul_indexed"))
    acquired_before_change = bool(gains.get("property_acquired_before_23jul", True))

    # Section 112A: one annual threshold, spent on the 12.5% gains first.
    exemption_left = float(policy.equity_exemption)
    used_from = min(ltcg_from, exemption_left)
    exemption_left -= used_from
    used_before = min(ltcg_before, exemption_left)
    taxable_ltcg_from = ltcg_from - used_from
    taxable_ltcg_before = ltcg_before - used_before

    # A resident's unused basic exemption goes against the dearest gains first.
    # Amounts and rates are kept in two parallel maps rather than one list of
    # mixed dicts, so the arithmetic below stays unambiguously numeric.
    amounts: dict[str, float] = {
        "equity_stcg_from": stcg_from,
        "property_before": prop_before,
        "equity_stcg_before": stcg_before,
        "equity_ltcg_from": taxable_ltcg_from,
        "property_from": prop_from,
        "equity_ltcg_before": taxable_ltcg_before,
        "debt_ltcg_before": debt_ltcg_before,
        "debt_ltcg_from": debt_ltcg_from,
    }
    rates: dict[str, float] = {
        "equity_stcg_from": policy.short_rate,
        "property_before": OTHER_LTCG_RATE_BEFORE,
        "equity_stcg_before": EQUITY_STCG_RATE_BEFORE,
        "equity_ltcg_from": policy.long_rate,
        "property_from": policy.long_rate,
        "equity_ltcg_before": EQUITY_LTCG_RATE_BEFORE,
        "debt_ltcg_before": OTHER_LTCG_RATE_BEFORE,
        "debt_ltcg_from": policy.long_rate,
    }

    remaining_exemption = max(0.0, basic_exemption_available) if resident_individual else 0.0
    exemption_used = 0.0
    for key in sorted(amounts, key=lambda k: rates[k], reverse=True):
        if remaining_exemption <= 0:
            break
        used = min(amounts[key], remaining_exemption)
        amounts[key] -= used
        remaining_exemption -= used
        exemption_used += used

    equity_stcg_tax = (
        amounts["equity_stcg_before"] * EQUITY_STCG_RATE_BEFORE
        + amounts["equity_stcg_from"] * policy.short_rate
    )
    equity_ltcg_tax = (
        amounts["equity_ltcg_before"] * EQUITY_LTCG_RATE_BEFORE
        + amounts["equity_ltcg_from"] * policy.long_rate
    )

    property_from_amount = amounts["property_from"]
    property_from_tax = property_from_amount * policy.long_rate
    indexation_used = False
    if gains.get("property_ltcg_from_23jul_indexed") is not None and acquired_before_change and resident_individual:
        # Second proviso to section 112(1): compute both ways and ignore the
        # excess. Only a resident individual or HUF may do this, and only for
        # land or buildings acquired before 23 July 2024.
        indexed_tax = max(0., prop_from_indexed - (prop_from - property_from_amount)) * policy.indexed_rate
        if indexed_tax < property_from_tax:
            property_from_tax = indexed_tax
            indexation_used = True

    property_ltcg_tax = (
        amounts["property_before"] * OTHER_LTCG_RATE_BEFORE + property_from_tax
    )
    debt_ltcg_tax = (
        amounts["debt_ltcg_before"] * OTHER_LTCG_RATE_BEFORE
        + amounts["debt_ltcg_from"] * policy.long_rate
    )

    # Section 112A(2) limits the amount subject to the special rate.
    # Neither that threshold nor unused basic exemption removes income
    # from the total used for form selection and the surcharge bands.
    total_gains = (stcg_before + stcg_from + ltcg_before + ltcg_from
                   + prop_before + prop_from + debt_ltcg_before + debt_ltcg_from)

    return {
        "equity_stcg_tax": equity_stcg_tax,
        "equity_ltcg_tax": equity_ltcg_tax,
        "property_ltcg_tax": property_ltcg_tax,
        "debt_ltcg_tax": debt_ltcg_tax,
        "total_capital_gains_tax": (
            equity_stcg_tax + equity_ltcg_tax + property_ltcg_tax + debt_ltcg_tax
        ),
        "total_gains": total_gains,
        "basic_exemption_used": exemption_used,
        "section_112a_exemption_used": used_before + used_from,
        "indexation_option_used": indexation_used,
        "taxable_by_category": amounts,
        "rates": rates,
        "dates_assumed": policy.split_gains and _dates_were_assumed(gains),
    }


def _dates_were_assumed(gains: dict) -> bool:
    """True when a gain was given without a period, so post-July rates were
    applied to it. The taxpayer is warned, because the assumption costs them
    money if the sale was actually before 23 July."""
    for base in ("equity_stcg", "equity_ltcg", "property_ltcg", "debt_ltcg"):
        stated_split = gains.get(f"{base}_before_23jul") or gains.get(f"{base}_from_23jul")
        if _num(gains.get(base)) > 0 and not stated_split:
            return True
    return False


# Kept for callers and tests that only need one category at the current rates.
def compute_equity_stcg_tax(stcg_amount: float) -> float:
    return max(0.0, _num(stcg_amount)) * EQUITY_STCG_RATE_FROM


def compute_equity_ltcg_tax(ltcg_amount: float) -> float:
    taxable = max(0.0, _num(ltcg_amount) - EQUITY_LTCG_EXEMPTION)
    return taxable * EQUITY_LTCG_RATE_FROM


def compute_property_ltcg_tax(ltcg_amount: float) -> float:
    return max(0.0, _num(ltcg_amount)) * OTHER_LTCG_RATE_FROM


def check_gains(gains: dict, policy: Policy, resident: bool) -> None:
    """Only classified positive amounts. Never infer a loss set-off or holding period."""
    for key, value in gains.items():
        if key in _NON_AMOUNT_KEYS or value is None:
            continue
        if _num(value) < 0 or ("loss" in key and _num(value)):
            raise ValueError("Capital losses and carry-forward require manual review.")
        if not policy.split_gains and key.endswith("_before_23jul") and _num(value):
            raise ValueError("Pre-23 July 2024 transfers belong to a different period.")
    if policy.split_gains:
        return
    if _num(gains.get("unsupported_gain")):
        raise ValueError("Unclassified gains need manual review.")
    if _num(gains.get("debt_ltcg")) or _num(gains.get("debt_ltcg_from_23jul")):
        raise ValueError("Debt fund classification and holding period require manual review.")
    if _split(gains, "property_ltcg")[1] and resident:
        if "property_acquired_before_23jul" not in gains:
            raise ValueError("Provide the property acquisition date for indexation review.")
        if gains["property_acquired_before_23jul"] and gains.get("property_ltcg_from_23jul_indexed") is None:
            raise ValueError("Provide the indexed comparison for pre-transition property.")


def verify_holding_dates(raw: dict, policy: Policy) -> None:
    """Check a single identified transfer. Aggregates require broker classification."""
    for kind, months in zip(("equity", "property"), policy.qualifying_gains_months):
        sale = raw.get(kind + "_sale_date")
        if not sale:
            continue
        sold = date.fromisoformat(str(sale))
        if not date(policy.start, 4, 1) <= sold < date(policy.start + 1, 4, 1):
            raise ValueError("Transfer date is outside the selected period.")
        acquisition = raw.get(kind + "_acquisition_date")
        if not acquisition:
            raise ValueError("Check the acquisition date and holding period.")
        acquired = date.fromisoformat(str(acquisition))
        year = acquired.year + months // 12
        anniversary = date(year, acquired.month, min(acquired.day, monthrange(year, acquired.month)[1]))
        opposite = "_ltcg" if sold <= anniversary else "_stcg"
        if sold < acquired or any(_split(raw, kind + opposite)):
            raise ValueError("Transfer dates conflict with the reported holding period.")
